"""Monthly average day-ahead wholesale electricity prices for European countries, from Ember.

Ember publishes European wholesale electricity prices (https://ember-energy.org/data/european-wholesale-electricity-price-data),
sourced from ENTSO-E, EMR (UK) and SEMOpx (Ireland), with missing hours filled from nearby values and averaged to
months. Prices are in euros per megawatt hour. Most countries start in January 2015; some later, and a few have gaps
(Switzerland, Montenegro, North Macedonia, Albania, Kosovo, Moldova). The current month is included while it is still
running, so the models flag complete months.

Raw columns: `country, iso3, month, price_eur_per_mwh`. One row per country and month.

Edition: the newest month plus a short fingerprint of the file, so a load happens whenever Ember revises it.

Guards: the expected headings, at least `MINIMUM_ROWS` rows, no country and month twice, every price must parse, the
UK, France and Germany must be there, and nothing may start before 2015.

Licence: Creative Commons Attribution 4.0 (CC BY 4.0): "All content is released under a Creative Commons Attribution
Licence (CC-BY-4.0)". Credit Ember.
"""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import date
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number
from loaders.sources.http import BROWSER_HEADERS, TIMEOUT

URL = "https://files.ember-energy.org/public-downloads/price/outputs/european_wholesale_electricity_price_data_monthly.csv"
TABLE = "ember_wholesale_prices_monthly"
SCHEMA: Schema = [("country", "STRING"), ("iso3", "STRING"), ("month", "DATE"), ("price_eur_per_mwh", "FLOAT64")]
HEADINGS = ["Country", "ISO3 Code", "Date", "Price (EUR/MWhe)"]
REQUIRED = ("GBR", "FRA", "DEU")
FIRST = "2015-01-01"
MINIMUM_ROWS = 3_000


def parse(text: str) -> list[list[str]]:
    reader = csv.reader(io.StringIO(text))
    headings = next(reader, [])
    if headings != HEADINGS:
        raise ValueError(f"headings are {headings}, expected {HEADINGS}")
    out = []
    for row in reader:
        if not row:
            continue
        country, iso3, month, price = (c.strip() for c in row)
        date.fromisoformat(month)
        if month < FIRST:
            raise ValueError(f"{country} {month}: earlier than {FIRST}")
        out.append([country, iso3, month, number(price, where=f"{country} {month}")])
    return out


def check(rows: list[list[str]]) -> None:
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} rows, expected at least {MINIMUM_ROWS}; the file looks truncated")
    check_unique(rows, key=(1, 2), label="country, month")
    missing = [c for c in REQUIRED if c not in {r[1] for r in rows}]
    if missing:
        raise ValueError(f"missing countries: {missing}")


def _download() -> str:
    response = requests.get(URL, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.content.decode("utf-8-sig")


def edition() -> str:
    text = _download()
    rows = parse(text)
    return f"{max(r[2] for r in rows)[:7]} ({hashlib.sha256(text.encode()).hexdigest()[:8]})"


def load(client, workdir: Path) -> dict[str, int]:
    rows = parse(_download())
    check(rows)
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
