"""Great Britain's electricity generation mix and carbon intensity, every half hour from 2009, from NESO.

The National Energy System Operator publishes its "Historic GB Generation Mix" on the NESO data portal
(https://www.neso.energy/data-portal/historic-generation-mix) as one CSV, refreshed daily. Each row is a half hour, in
UTC, with the average output of each kind of generation in megawatts and the grid's carbon intensity in grams of CO2
per kWh. The file's download address is looked up from the portal's catalogue each time, because it can change.

Raw columns: `half_hour_utc, gas_mw, coal_mw, nuclear_mw, wind_mw, embedded_wind_mw, hydro_mw, imports_mw,
biomass_mw, other_mw, solar_mw, storage_mw, generation_mw, carbon_intensity`. The publisher's percentage columns are
left out because dbt can work them out.

Edition: the newest half hour in the file.

Guards: the columns must be there, half hours must not repeat, the file must start in January 2009, have at least
`MINIMUM_ROWS` rows, and every figure must be a plain number.

Licence: NESO Open Data Licence, which allows commercial and non-commercial reuse with the attribution
"Supported by National Energy SO Open Data".
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number
from loaders.sources.http import BROWSER_HEADERS, TIMEOUT

CATALOGUE = "https://api.neso.energy/api/3/action/package_show?id=historic-generation-mix"
TABLE = "neso_generation_mix"
# raw column: NESO's heading
COLUMNS = {
    "gas_mw": "GAS", "coal_mw": "COAL", "nuclear_mw": "NUCLEAR", "wind_mw": "WIND", "embedded_wind_mw": "WIND_EMB",
    "hydro_mw": "HYDRO", "imports_mw": "IMPORTS", "biomass_mw": "BIOMASS", "other_mw": "OTHER", "solar_mw": "SOLAR",
    "storage_mw": "STORAGE", "generation_mw": "GENERATION", "carbon_intensity": "CARBON_INTENSITY",
}
SCHEMA: Schema = [("half_hour_utc", "DATETIME")] + [(c, "FLOAT64") for c in COLUMNS]
FIRST = "2009-01-01T00:00:00"
MINIMUM_ROWS = 300_000


def csv_url(catalogue: dict) -> str:
    """The download address of the generation mix CSV in the portal's catalogue entry."""
    urls = [r["url"] for r in catalogue["result"]["resources"] if str(r.get("url", "")).lower().endswith(".csv")]
    if len(urls) != 1:
        raise ValueError(f"expected one CSV in the catalogue entry, found {len(urls)}")
    return urls[0]


def parse(text: str) -> list[list[str]]:
    reader = csv.DictReader(io.StringIO(text))
    missing = [h for h in ["DATETIME", *COLUMNS.values()] if h not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    out = []
    for row in reader:
        stamp = row["DATETIME"].strip()
        datetime.fromisoformat(stamp)
        values = [number(row[h].strip(), where=f"{stamp}, {h}") for h in COLUMNS.values()]
        out.append([stamp, *values])
    return out


def check(rows: list[list[str]]) -> None:
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} half hours, expected at least {MINIMUM_ROWS}; the file looks truncated")
    check_unique(rows, key=(0,), label="half hour")
    first = min(r[0] for r in rows)
    if first != FIRST:
        raise ValueError(f"the file should start at {FIRST} but starts at {first}")


def _download() -> str:
    catalogue = requests.get(CATALOGUE, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    catalogue.raise_for_status()
    response = requests.get(csv_url(catalogue.json()), headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.content.decode("utf-8-sig")


def edition() -> str:
    return max(r[0] for r in parse(_download()))


def load(client, workdir: Path) -> dict[str, int]:
    rows = parse(_download())
    check(rows)
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
