"""US imports of AI hardware by product and country, monthly from 2013, from the Census Bureau's trade API.

The API's `timeseries/intltrade/imports/hs` endpoint gives the value, quantity and duty of US imports for every
ten digit product code and country of origin. This loader takes the product groups that make up AI hardware:

- 8542: chips (integrated circuits): processors, memory, amplifiers and others
- 8471: computers, servers and storage drives
- 8473: computer parts, including circuit boards and memory modules
- 8486: machines for making chips
- 851762: network switches, routers and other data communication equipment
- 852351: solid state storage

One request is made per product group and year (a year takes a minute or two; month by month is several
times slower). Every ten digit code under the group is kept, with the
publisher's own description, so nothing is lost when a code is split or retired. Graphics chips (GPUs) and
central processors (CPUs), for example, shared one code until July 2024.

Raw columns: `month, country_code, country_name, product_code, product_description, general_value_usd,
consumption_value_usd, calculated_duty_usd, quantity, quantity_unit`. One row per month, country and product with
anything imported. The API also returns totals for groups of countries (the European Union, Asia, all countries);
those are dropped, so adding up the rows never counts anything twice.

- `general_value_usd` is everything that arrived in the country.
- `consumption_value_usd` is what cleared customs for use in the country, which is what duty is charged on.
- `calculated_duty_usd` is Census's estimate of the duty owed.

Edition: the newest month the API has. Census revises earlier months, so every month is reloaded each time.

Guards: every month from January 2013 to the newest must be present with at least `MINIMUM_ROWS_PER_MONTH` rows,
every number must be a whole number, and no month, country and product may repeat.

The API needs a free key (https://api.census.gov/data/key_signup.html), read from `CENSUS_API_KEY` or, on a
laptop, from `~/.census_api_key`. The key is sent only to api.census.gov and is never written to logs.

Licence: US government work, in the public domain. Census asks to be cited as the source.
"""

from __future__ import annotations

import csv
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, check_unique

URL = "https://api.census.gov/data/timeseries/intltrade/imports/hs"
TABLE = "census_imports"
SCHEMA: Schema = [
    ("month", "DATE"), ("country_code", "STRING"), ("country_name", "STRING"), ("product_code", "STRING"),
    ("product_description", "STRING"), ("general_value_usd", "INT64"), ("consumption_value_usd", "INT64"),
    ("calculated_duty_usd", "INT64"), ("quantity", "INT64"), ("quantity_unit", "STRING"),
]
PRODUCT_GROUPS = ("8542", "8471", "8473", "8486", "851762", "852351")
FIELDS = ("CTY_CODE", "CTY_NAME", "I_COMMODITY", "I_COMMODITY_LDESC", "GEN_VAL_MO", "CON_VAL_MO", "CAL_DUT_MO",
          "GEN_QY1_MO", "UNIT_QY1")
FIRST_MONTH = (2013, 1)
MINIMUM_ROWS_PER_MONTH = 1000
WORKERS = 6
TIMEOUT = 900
ATTEMPTS = 4


def api_key() -> str:
    key = os.environ.get("CENSUS_API_KEY", "").strip()
    if not key:
        file = Path.home() / ".census_api_key"
        if file.exists():
            key = file.read_text().strip()
    if not key:
        raise RuntimeError("no Census API key: set CENSUS_API_KEY or write the key to ~/.census_api_key")
    return key


def is_country(code: str) -> bool:
    """True for a single country. Groups of countries have codes starting with 0, containing X, or `-`."""
    return len(code) == 4 and code.isdigit() and code[0] != "0"


def parse(payload: list[list[str]]) -> list[list[str]]:
    """Raw rows from one API response: single countries only, and only where something was imported."""
    header, body = payload[0], payload[1:]
    at = {name: header.index(name) for name in (*FIELDS, "time")}
    out = []
    for row in body:
        code = row[at["CTY_CODE"]]
        if not is_country(code):
            continue
        numbers = [row[at[name]] or "0" for name in ("GEN_VAL_MO", "CON_VAL_MO", "CAL_DUT_MO", "GEN_QY1_MO")]
        for name, text in zip(("GEN_VAL_MO", "CON_VAL_MO", "CAL_DUT_MO", "GEN_QY1_MO"), numbers):
            if not text.lstrip("-").isdigit():
                raise ValueError(f"{row[at['time']]}, {code}, {row[at['I_COMMODITY']]}: {name} is {text!r}, "
                                 "not a whole number")
        if all(text == "0" for text in numbers):
            continue
        unit = row[at["UNIT_QY1"]] or ""
        out.append([f"{row[at['time']]}-01", code, row[at["CTY_NAME"]], row[at["I_COMMODITY"]],
                    row[at["I_COMMODITY_LDESC"]], *numbers, "" if unit == "-" else unit])
    return out


def check_months(rows: list[list[str]], newest: str) -> None:
    """Raise unless every month from `FIRST_MONTH` to `newest` is present and looks whole."""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[0][:7]] = counts.get(row[0][:7], 0) + 1
    numbers = [int(m[:4]) * 12 + int(m[5:7]) - 1 for m in counts]
    check_periods(numbers, noun="month", show=lambda n: f"{n // 12}-{n % 12 + 1:02d}",
                  first=FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1)
    if max(counts) != newest:
        raise ValueError(f"newest month loaded is {max(counts)} but the API's newest is {newest}")
    for month, count in sorted(counts.items()):
        if count < MINIMUM_ROWS_PER_MONTH:
            raise ValueError(f"{month}: only {count} rows, expected at least {MINIMUM_ROWS_PER_MONTH}; "
                             "the month looks truncated")


def _get(params: dict[str, str]) -> list[list[str]] | None:
    """One API call. Returns None when the API has nothing for the request (HTTP 204)."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = requests.get(URL, params={**params, "key": api_key()}, timeout=TIMEOUT,
                                    allow_redirects=False)
            if response.status_code == 204:
                return None
            if response.status_code == 302:
                raise RuntimeError("the Census API rejected the key")
            response.raise_for_status()
            return response.json()
        except RuntimeError:
            raise
        except Exception as error:
            if attempt == ATTEMPTS:
                # Never include the URL: it carries the key.
                raise IOError(f"Census API failed for {params.get('I_COMMODITY')} {params.get('time')}: "
                              f"{type(error).__name__}") from None
            time.sleep(5 * attempt)
    return None


def newest_month(today: date | None = None) -> str:
    """The newest month the API has, as `YYYY-MM`."""
    today = today or date.today()
    payload = _get({"get": "GEN_VAL_MO", "time": f"from {today.year - 1}-01", "COMM_LVL": "HS6",
                    "I_COMMODITY": "854231", "CTY_CODE": "-"})
    if not payload:
        raise ValueError("the Census API returned no recent months")
    at = payload[0].index("time")
    return max(row[at] for row in payload[1:])


def edition() -> str:
    return newest_month()


def _fetch(group: str, year: int) -> list[list[str]]:
    """Every month the API has of `year` for one product group."""
    payload = _get({"get": ",".join(FIELDS), "time": str(year), "COMM_LVL": "HS10", "I_COMMODITY": f"{group}*"})
    return parse(payload) if payload else []


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    newest = newest_month()
    jobs = [(group, year) for year in range(FIRST_MONTH[0], int(newest[:4]) + 1) for group in PRODUCT_GROUPS]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        rows = [row for part in pool.map(lambda job: _fetch(*job), jobs) for row in part]
    check_unique(rows, key=(0, 1, 3), label="month, country, product")
    check_months(rows, newest)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
