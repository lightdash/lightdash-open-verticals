"""Electricity generation, demand and emissions by country, month and source, from Ember.

Ember, the energy think tank, publishes one monthly file for 88 countries and regions
(https://ember-energy.org/data/monthly-electricity-data), updated twice a month. Since July 2026 it has one row per
area, month and electricity source, with the measures as columns. Sources are fuels (Coal, Gas, Nuclear, Wind, Solar
and so on), aggregates flagged by `Is aggregated source` (Total generation, Clean, Fossil, Renewables, Wind and solar,
...), Demand and Net imports. Total emissions and the overall emissions intensity are on the `Total generation` row.

Raw columns: `area, iso3, month, area_type, source, is_aggregate, generation_twh, share_of_generation_pct,
emissions_mtco2e, emissions_intensity_g_per_kwh, continent, ember_region, is_eu_member, is_oecd_member`. One row per
area, month and source, every area kept (countries and Ember's regions such as EU and World). The year-on-year columns
are left out because they can be worked out from these. Blank where Ember has no figure (Demand has no emissions).

Edition: the newest month plus a short fingerprint of the file, so a load happens whenever Ember revises it.

Guards: the columns this loader reads must be there, at least `MINIMUM_ROWS` rows, no area, month and source twice,
every number must parse, the UK and France must have a total generation row, and the newest month must be no more
than `MAX_AGE_MONTHS` old.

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

URL = "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_monthly_global.csv"
TABLE = "ember_generation_monthly"
SCHEMA: Schema = [
    ("area", "STRING"), ("iso3", "STRING"), ("month", "DATE"), ("area_type", "STRING"), ("source", "STRING"),
    ("is_aggregate", "BOOL"), ("generation_twh", "FLOAT64"), ("share_of_generation_pct", "FLOAT64"),
    ("emissions_mtco2e", "FLOAT64"), ("emissions_intensity_g_per_kwh", "FLOAT64"), ("continent", "STRING"),
    ("ember_region", "STRING"), ("is_eu_member", "BOOL"), ("is_oecd_member", "BOOL"),
]
# raw column: Ember's heading
COLUMNS = {
    "area": "Area", "iso3": "ISO 3 code", "month": "Date", "area_type": "Area type", "source": "Electricity source",
    "is_aggregate": "Is aggregated source", "generation_twh": "Generation (TWh)",
    "share_of_generation_pct": "Share of generation (%)", "emissions_mtco2e": "Emissions (MtCO2e)",
    "emissions_intensity_g_per_kwh": "Emissions intensity (gCO2e/kWh)", "continent": "Continent",
    "ember_region": "Ember region", "is_eu_member": "EU member", "is_oecd_member": "OECD member",
}
NUMBERS = {"generation_twh", "share_of_generation_pct", "emissions_mtco2e", "emissions_intensity_g_per_kwh"}
BOOLEANS = {"is_aggregate", "is_eu_member", "is_oecd_member"}
REQUIRED_AREAS = ("GBR", "FRA")
TOTAL = "Total generation"
MINIMUM_ROWS = 100_000
MAX_AGE_MONTHS = 6


def _boolean(text: str, where: str) -> str:
    if text not in ("True", "False"):
        raise ValueError(f"{where}: {text!r} is not True or False")
    return "true" if text == "True" else "false"


def parse(text: str) -> list[list[str]]:
    reader = csv.DictReader(io.StringIO(text))
    missing = [h for h in COLUMNS.values() if h not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    out = []
    for row in reader:
        values = []
        for column, heading in COLUMNS.items():
            value = (row[heading] or "").strip()
            where = f"{row['Area']} {row['Date']} {row['Electricity source']}, {heading}"
            if column in NUMBERS:
                value = number(value, where=where)
            elif column in BOOLEANS:
                value = _boolean(value, where)
            elif column == "month":
                date.fromisoformat(value)
            values.append(value)
        out.append(values)
    return out


def check(rows: list[list[str]], today: date | None = None) -> None:
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} rows, expected at least {MINIMUM_ROWS}; the file looks truncated")
    check_unique(rows, key=(0, 2, 4), label="area, month, source")
    totals = {r[1] for r in rows if r[4] == TOTAL}
    missing = [a for a in REQUIRED_AREAS if a not in totals]
    if missing:
        raise ValueError(f"no total generation for {missing}")
    newest = date.fromisoformat(max(r[2] for r in rows))
    today = today or date.today()
    age = (today.year - newest.year) * 12 + today.month - newest.month
    if age > MAX_AGE_MONTHS:
        raise ValueError(f"the newest month is {newest:%Y-%m}, more than {MAX_AGE_MONTHS} months old")


def _download() -> str:
    response = requests.get(URL, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.content.decode("utf-8-sig")


def edition() -> str:
    text = _download()
    newest = max(line.split(",")[2] for line in text.splitlines()[1:] if line.count(",") > 2)
    return f"{newest[:7]} ({hashlib.sha256(text.encode()).hexdigest()[:8]})"


def load(client, workdir: Path) -> dict[str, int]:
    rows = parse(_download())
    check(rows)
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
