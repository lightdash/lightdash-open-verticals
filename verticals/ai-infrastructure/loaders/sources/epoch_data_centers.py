"""The world's largest AI data centres and how each grows over time, from Epoch AI's frontier data centres dataset.

Epoch AI tracks about a hundred of the largest AI data centres (https://epoch.ai/data/ai-data-centers) from satellite
images, permits and company statements: owner, users, country and address, and a timeline of dated observations and
announced plans with the buildings running, power, computing power and capital cost at each date. Plans run to 2030.

Raw tables:

- `epoch_data_centers`: `name, owner, users, project, country, address, h100_equivalents, power_mw,
  capital_cost_usd_bn, chip_types, investors, construction_companies, energy_companies`. One row per data centre,
  with its current figures.
- `epoch_data_center_timelines`: `data_center, observed_on, construction_status, buildings_operational,
  it_power_mw, power_mw, h100_equivalents, capital_cost_usd_bn, compute_cost_usd_bn, construction_cost_usd_bn,
  operating_cost_usd_bn, water_use_mgd`. One row per data centre and date. Dates after the load are plans.

Owners and users carry Epoch's confidence tags (`#confident`, `#likely`, `#speculative`), which the models split off.
Costs are in billions of 2025 US dollars.

Edition: a short fingerprint of the zip file.

Guards: the columns used must be there, at least `MINIMUM_DATA_CENTERS` data centres, no name twice, no data centre
and date twice, every timeline row names a listed data centre, and every number and date must parse.

Licence: Creative Commons Attribution 4.0 (CC BY 4.0). Cite Epoch AI.
"""

from __future__ import annotations

from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique
from loaders.sources import epoch_zip

URL = "https://epoch.ai/data/data_centers/data_centers.zip"
CENTERS_TABLE, TIMELINES_TABLE = "epoch_data_centers", "epoch_data_center_timelines"
MINIMUM_DATA_CENTERS = 50

CENTERS_COLUMNS = {
    "name": "Name", "owner": "Owner", "users": "Users", "project": "Project", "country": "Country", "address": "Address",
    "h100_equivalents": "Current H100 equivalents", "power_mw": "Current power (MW)",
    "capital_cost_usd_bn": "Current total capital cost (2025 USD billions)", "chip_types": "Current chip types",
    "investors": "Investors", "construction_companies": "Construction companies", "energy_companies": "Energy companies",
}
TIMELINES_COLUMNS = {
    "data_center": "Data center", "observed_on": "Date", "construction_status": "Construction status",
    "buildings_operational": "Buildings operational", "it_power_mw": "IT power (MW)", "power_mw": "Power (MW)",
    "h100_equivalents": "H100 equivalents", "capital_cost_usd_bn": "Total capital cost (2025 USD billions)",
    "compute_cost_usd_bn": "Compute cost (2025 USD billions)", "construction_cost_usd_bn": "Construction cost (2025 USD billions)",
    "operating_cost_usd_bn": "Annual operating cost (2025 USD billions)", "water_use_mgd": "Water use (MGD)",
}
NUMBERS = {"h100_equivalents", "power_mw", "capital_cost_usd_bn", "buildings_operational", "it_power_mw",
           "compute_cost_usd_bn", "construction_cost_usd_bn", "operating_cost_usd_bn", "water_use_mgd"}
DATES = {"observed_on"}


def _schema(columns: dict[str, str]) -> Schema:
    return [(c, "FLOAT64" if c in NUMBERS else "DATE" if c in DATES else "STRING") for c in columns]


def read(blob: bytes) -> tuple[list[list[str]], list[list[str]]]:
    centers = epoch_zip.parse(epoch_zip.member(blob, "data_centers.csv"), CENTERS_COLUMNS, numbers=NUMBERS, dates=DATES, label="data centres")
    timelines = epoch_zip.parse(epoch_zip.member(blob, "data_center_timelines.csv"), TIMELINES_COLUMNS, numbers=NUMBERS, dates=DATES, label="timelines")
    centers = [r for r in centers if r[0]]
    timelines = [r for r in timelines if r[0] and r[1]]
    if len(centers) < MINIMUM_DATA_CENTERS:
        raise ValueError(f"only {len(centers)} data centres, expected at least {MINIMUM_DATA_CENTERS}; the file looks truncated")
    check_unique(centers, key=(0,), label="data centre")
    check_unique(timelines, key=(0, 1), label="data centre, date")
    names = {r[0] for r in centers}
    unknown = sorted({r[0] for r in timelines} - names)
    if unknown:
        raise ValueError(f"timelines name data centres that are not listed: {unknown[:5]}")
    return centers, timelines


def edition() -> str:
    return epoch_zip.fingerprint(epoch_zip.fetch(URL))


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    centers, timelines = read(epoch_zip.fetch(URL))
    return {
        CENTERS_TABLE: replace_table(client, CENTERS_TABLE, epoch_zip.write(centers, workdir / f"{CENTERS_TABLE}.csv"), _schema(CENTERS_COLUMNS)),
        TIMELINES_TABLE: replace_table(client, TIMELINES_TABLE, epoch_zip.write(timelines, workdir / f"{TIMELINES_TABLE}.csv"), _schema(TIMELINES_COLUMNS)),
    }
