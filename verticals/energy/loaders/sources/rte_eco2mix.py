"""RTE éCO2mix: France's electricity demand, generation by source, CO2 intensity and cross-border trade.

RTE, the French grid operator, publishes éCO2mix on the ODRÉ open data portal as four datasets: a national and a
regional series, each as "consolidated" history (checked figures, a few months behind) and a "real-time" feed (the last
three months, estimates). The real-time feed starts where the consolidated one stops, and both are loaded so the tables
run from 2023 to yesterday. dbt keeps the consolidated row wherever the two overlap.

Raw tables, both at half-hour grain (the national feed also has quarter-hour rows, which hold forecasts only):

- `rte_eco2mix_national`: `ts, source, demand_mw, forecast_d1_mw, forecast_d_mw`, one column of MW per fuel,
  `physical_exchange_mw, co2_g_per_kwh` and one column of MW per border.
- `rte_eco2mix_regional`: `ts, source, region_code, region_name, demand_mw`, one column of MW per fuel and
  `physical_exchange_mw`, for the 12 mainland regions. Corsica is not in éCO2mix.

`source` is `consolidated` or `realtime`. Exchange and border columns keep RTE's sign: positive is power coming in.

Edition: the newest day with a filled demand figure in the national real-time feed.

On the day the clocks go forward RTE publishes rows for 02:00 to 02:59 local time, an hour that does not exist, under
the same instants as 03:00 to 03:59. Those rows are dropped: a row is kept only when its published local date and time
match its instant in Paris time.

Guards: every numeric cell is a plain number (RTE writes `ND` or `-` for a missing value, loaded as empty), no
timestamp repeats within a source, the regional table holds exactly 12 regions, and the national consolidated series
has at least 40,000 half hours.

Licence: Licence Ouverte v2.0 (Etalab).
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number
from loaders.sources import http

API = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets"
START = "2023-01-01T00:00:00Z"
MISSING = {"", "ND", "-"}
PARIS = ZoneInfo("Europe/Paris")
# The publisher's local date and time, read only to drop rows for an hour that never happened.
LOCAL_FIELDS = ["date", "heure"]
MIN_NATIONAL_CONSOLIDATED = 40_000

# Our column -> the publisher's field, in table order. The first is the timestamp, the rest are whole numbers.
NATIONAL_FIELDS = {
    "ts": "date_heure", "demand_mw": "consommation", "forecast_d1_mw": "prevision_j1", "forecast_d_mw": "prevision_j",
    "oil_mw": "fioul", "coal_mw": "charbon", "gas_mw": "gaz", "nuclear_mw": "nucleaire", "wind_mw": "eolien",
    "solar_mw": "solaire", "hydro_mw": "hydraulique", "pumping_mw": "pompage", "bioenergy_mw": "bioenergies",
    "physical_exchange_mw": "ech_physiques", "co2_g_per_kwh": "taux_co2", "flow_england_mw": "ech_comm_angleterre",
    "flow_spain_mw": "ech_comm_espagne", "flow_italy_mw": "ech_comm_italie", "flow_switzerland_mw": "ech_comm_suisse",
    "flow_germany_belgium_mw": "ech_comm_allemagne_belgique",
}
REGIONAL_FIELDS = {
    "ts": "date_heure", "region_code": "code_insee_region", "region_name": "libelle_region",
    "demand_mw": "consommation", "thermal_mw": "thermique", "nuclear_mw": "nucleaire", "wind_mw": "eolien",
    "solar_mw": "solaire", "hydro_mw": "hydraulique", "pumping_mw": "pompage", "bioenergy_mw": "bioenergies",
    "physical_exchange_mw": "ech_physiques",
}
REGIONAL_TEXT = {"region_code", "region_name"}

NATIONAL_TABLE = "rte_eco2mix_national"
REGIONAL_TABLE = "rte_eco2mix_regional"
NATIONAL_SCHEMA: Schema = [("ts", "TIMESTAMP"), ("source", "STRING")] + [(c, "INT64") for c in list(NATIONAL_FIELDS)[1:]]
REGIONAL_SCHEMA: Schema = ([("ts", "TIMESTAMP"), ("source", "STRING"), ("region_code", "STRING"), ("region_name", "STRING")]
                           + [(c, "INT64") for c in REGIONAL_FIELDS if c not in REGIONAL_TEXT and c != "ts"])

# (dataset id, our `source`)
NATIONAL_DATASETS = [("eco2mix-national-cons-def", "consolidated"), ("eco2mix-national-tr", "realtime")]
REGIONAL_DATASETS = [("eco2mix-regional-cons-def", "consolidated"), ("eco2mix-regional-tr", "realtime")]


def clean(text: str, *, where: str = "") -> str:
    """A numeric cell as a whole number in text, or empty when the publisher marks it missing."""
    value = text.strip().strip('"').strip()
    if value in MISSING:
        return ""
    number(value, where=where)
    whole, _, decimals = value.partition(".")
    if decimals.strip("0"):
        raise ValueError(f"{where}: {text!r} is not a whole number")
    return whole


def _records(text: str, fields: dict[str, str]) -> list[dict[str, str]]:
    reader = csv.DictReader(text.lstrip("﻿").splitlines(), delimiter=";")
    missing = [f for f in LOCAL_FIELDS + list(fields.values()) if f not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"the export has no column {missing[0]!r}")
    return list(reader)


def _wanted(record: dict[str, str]) -> bool:
    """True for a half hour that happened. On the day the clocks go forward RTE also publishes 02:00 to 02:59 local,
    an hour that does not exist, under the same instants as 03:00 to 03:59."""
    ts = record["date_heure"]
    if ts[14:16] not in ("00", "30"):
        return False
    local = datetime.fromisoformat(ts).astimezone(PARIS)
    return (record["date"], record["heure"]) == (local.strftime("%Y-%m-%d"), local.strftime("%H:%M"))


def national_rows(text: str, *, source: str) -> list[list[str]]:
    """`[ts, source, numbers...]` for each half hour with a demand figure."""
    numeric = list(NATIONAL_FIELDS.values())[1:]
    rows = []
    for record in _records(text, NATIONAL_FIELDS):
        ts = record["date_heure"]
        if not _wanted(record) or clean(record["consommation"], where=f"national, {ts}, consommation") == "":
            continue
        rows.append([ts, source] + [clean(record[f], where=f"national, {ts}, {f}") for f in numeric])
    return rows


def regional_rows(text: str, *, source: str) -> list[list[str]]:
    """`[ts, source, region_code, region_name, numbers...]` for each region and half hour with a demand figure."""
    numeric = [f for c, f in REGIONAL_FIELDS.items() if c not in REGIONAL_TEXT and c != "ts"]
    rows = []
    for record in _records(text, REGIONAL_FIELDS):
        ts, code = record["date_heure"], record["code_insee_region"].strip()
        if not _wanted(record) or clean(record["consommation"], where=f"region {code}, {ts}, consommation") == "":
            continue
        rows.append([ts, source, code, record["libelle_region"].strip()]
                    + [clean(record[f], where=f"region {code}, {ts}, {f}") for f in numeric])
    return rows


def check_regions(rows: list[list[str]]) -> None:
    codes = {row[2] for row in rows}
    if len(codes) != 12:
        raise ValueError(f"expected 12 regions, found {len(codes)}: {sorted(codes)}")


def _export(dataset: str, fields: dict[str, str], workdir: Path) -> str:
    target = Path(workdir) / f"{dataset}.csv"
    http.download(f"{API}/{dataset}/exports/csv", target, headers=http.BROWSER_HEADERS, params={
        "where": f'date_heure >= "{START}" and consommation is not null',
        "select": ",".join(LOCAL_FIELDS + list(fields.values())),
        "delimiter": ";",
    })
    return target.read_text(encoding="utf-8")


def _write(rows: list[list[str]], target: Path) -> Path:
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return target


def edition() -> str:
    newest = http.get_json(
        f"{API}/eco2mix-national-tr/records?where=consommation%20is%20not%20null"
        "&order_by=date_heure%20desc&limit=1&select=date")
    return newest["results"][0]["date"]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)

    national = []
    for dataset, source in NATIONAL_DATASETS:
        rows = national_rows(_export(dataset, NATIONAL_FIELDS, workdir), source=source)
        if source == "consolidated" and len(rows) < MIN_NATIONAL_CONSOLIDATED:
            raise ValueError(f"{dataset}: only {len(rows)} half hours since 2023, expected at least "
                             f"{MIN_NATIONAL_CONSOLIDATED}; the export looks truncated")
        national.extend(rows)
    check_unique(national, key=[0, 1], label="ts, source")

    regional = []
    for dataset, source in REGIONAL_DATASETS:
        regional.extend(regional_rows(_export(dataset, REGIONAL_FIELDS, workdir), source=source))
    check_unique(regional, key=[0, 1, 2], label="ts, source, region_code")
    check_regions(regional)

    return {
        NATIONAL_TABLE: replace_table(client, NATIONAL_TABLE, _write(national, workdir / f"{NATIONAL_TABLE}.csv"),
                                      NATIONAL_SCHEMA),
        REGIONAL_TABLE: replace_table(client, REGIONAL_TABLE, _write(regional, workdir / f"{REGIONAL_TABLE}.csv"),
                                      REGIONAL_SCHEMA),
    }
