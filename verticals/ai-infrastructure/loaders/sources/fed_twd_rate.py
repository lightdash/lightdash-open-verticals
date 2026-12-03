"""New Taiwan dollars to the US dollar each working day from January 2000, from the Federal Reserve's H.10 release.

The Federal Reserve publishes the noon buying rate in New York for each currency it tracks in its H.10 release,
with each currency's full daily history as a web page with no key. For Taiwan it is
`https://www.federalreserve.gov/releases/h10/hist/dat00_ta.htm`: one row per working day, the rate as New Taiwan
dollars per US dollar, or `ND` (no data) on holidays. It is used to put Taiwanese companies' revenue in US dollars.

Raw columns: `rate_date, twd_per_usd`. One row per day the page lists; `twd_per_usd` is blank where it says `ND`.

Edition: the newest date with a rate.

Guards: the page must start in January 2000 and hold at least `MINIMUM_ROWS` days, every rate must be a positive
number, and no date may appear twice.

Licence: US government work, in the public domain. Cite the Board of Governors of the Federal Reserve System, H.10.
"""

from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique
from loaders.sources.http import BROWSER_HEADERS, TIMEOUT

URL = "https://www.federalreserve.gov/releases/h10/hist/dat00_ta.htm"
TABLE = "fed_twd_rate"
SCHEMA: Schema = [("rate_date", "DATE"), ("twd_per_usd", "FLOAT64")]
MINIMUM_ROWS = 6000
FIRST_YEAR = 2000
ROW = re.compile(r"<th[^>]*>\s*(\d{1,2}-[A-Z]{3}-\d{2})\s*</th>\s*<td[^>]*>\s*([^<]*?)\s*</td>", re.I)


def parse(html: str) -> list[list]:
    out = []
    for label, rate in ROW.findall(html):
        day = datetime.strptime(label.title(), "%d-%b-%y").date()
        if rate.upper() == "ND":
            out.append([day.isoformat(), ""])
            continue
        try:
            value = float(rate)
        except ValueError:
            raise ValueError(f"{label}: {rate!r} is not a rate") from None
        if value <= 0:
            raise ValueError(f"{label}: {rate!r} is not a positive rate")
        out.append([day.isoformat(), value])
    return out


def check_rows(rows: list[list]) -> None:
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} days, expected at least {MINIMUM_ROWS}; the page looks truncated")
    if min(r[0] for r in rows)[:4] != str(FIRST_YEAR):
        raise ValueError(f"the history should start in {FIRST_YEAR}")
    check_unique(rows, key=(0,), label="date")


def _download() -> list[list]:
    response = requests.get(URL, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return parse(response.text)


def edition() -> str:
    return max(r[0] for r in _download() if r[1] != "")


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    rows = _download()
    check_rows(rows)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
