"""CDRC retail centres: every retail centre in the UK, what kind it is, and how exposed it is to online shopping.

The Consumer Data Research Centre (CDRC, now part of the Geographic Data Service) draws a boundary round every cluster
of shops in the UK, from a high street parade to a regional shopping centre, and classifies it. The files sit behind
a free login on https://data.geods.ac.uk/dataset/retail-centre-boundaries-and-open-indicators, so a weekly job cannot
fetch them. They are fixed snapshots, downloaded once on 3 December 2026 and reduced to the CSV files in `data/cdrc/`
by `scripts/derive_cdrc_retail_centres.py`. This loader reads those files.

Tables:
- `cdrc_retail_centres`: the 6,423 retail centres of the 2021 boundaries (`Retail_Boundaries_UK.gpkg`), one row each:
  `rc_id, rc_name, classification, country, region, h3_cells, retail_units, area_km2, latitude, longitude`. The
  point is one inside the boundary, converted from British National Grid to latitude and longitude. `region` uses the
  same names as the ONS footfall regions.
- `cdrc_typology`: the 2022 typology for the 1,245 centres with at least 50 retail units: `rc_id, supergroup_id,
  supergroup_name, group_id, group_name`.
- `cdrc_indicators`: the open indicators for the same 1,245 centres: `rc_id, clone_town_score,
  supply_vulnerability_index, online_exposure_index, e_resilience_index, drive_time_catchment_imd_score,
  walking_catchment_imd_score`. The clone town score is blank for 177 centres, mostly retail parks.
- `cdrc_classification_hierarchy`: the 11 classification levels in order, with CDRC's description and colour.
- `cdrc_output_area_lookup`: which census output areas each centre overlaps, and what share of the centre lies in
  each: `rc_id, output_area_code, overlap_m2, share_of_centre`.

Edition: fixed, because the files do not change. It loads once and is skipped after that; use `FORCE=1` to reload.

Guards: each file must have its expected header and row count, every key must be unique, every typology, indicator
and lookup row must name a known centre, and every number must be plain.

Licence: UK Open Government Licence v3.0. The data for this research have been provided by the Consumer Data Research
Centre, an ESRC data investment, under project ID CDRC 498-01, ES/L011840/1; ES/L011891/1.
DOI 10.20390/retailcentres2022.
"""

from __future__ import annotations

import csv
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number

DATA = Path(__file__).resolve().parents[2] / "data" / "cdrc"
EDITION = "static-2022-retail-centres"


def _schema(*columns: str, types: dict[str, str]) -> Schema:
    return [(c, types.get(c, "STRING")) for c in columns]


# file, table, schema, key columns, expected rows
FILES: list[tuple[str, str, Schema, tuple[int, ...], int]] = [
    ("retail_centres.csv", "cdrc_retail_centres",
     _schema("rc_id", "rc_name", "classification", "country", "region", "h3_cells", "retail_units", "area_km2", "latitude", "longitude",
             types={"h3_cells": "INT64", "retail_units": "INT64", "area_km2": "FLOAT64", "latitude": "FLOAT64", "longitude": "FLOAT64"}),
     (0,), 6423),
    ("typology_2022.csv", "cdrc_typology",
     _schema("rc_id", "supergroup_id", "supergroup_name", "group_id", "group_name", types={}), (0,), 1245),
    ("indicators_2022.csv", "cdrc_indicators",
     _schema("rc_id", "clone_town_score", "supply_vulnerability_index", "online_exposure_index", "e_resilience_index",
             "drive_time_catchment_imd_score", "walking_catchment_imd_score",
             types={c: "FLOAT64" for c in ("clone_town_score", "supply_vulnerability_index", "online_exposure_index", "e_resilience_index",
                                           "drive_time_catchment_imd_score", "walking_catchment_imd_score")}),
     (0,), 1245),
    ("classification_hierarchy.csv", "cdrc_classification_hierarchy",
     _schema("hierarchy_order", "classification", "summary", "colour", types={"hierarchy_order": "INT64"}), (1,), 11),
    ("output_area_lookup.csv", "cdrc_output_area_lookup",
     _schema("rc_id", "output_area_code", "overlap_m2", "share_of_centre", types={"overlap_m2": "FLOAT64", "share_of_centre": "FLOAT64"}),
     (0, 1), 29516),
]


def read(path: Path, schema: Schema, *, key: tuple[int, ...], expected: int) -> list[list[str]]:
    """The data rows of one file, checked: header, row count, unique key and plain numbers."""
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        if header != [c for c, _ in schema]:
            raise ValueError(f"{Path(path).name}: unexpected header {header}")
        rows = [row for row in reader]
    if len(rows) != expected:
        raise ValueError(f"{Path(path).name}: {len(rows)} rows, expected {expected}")
    numeric = [i for i, (_, kind) in enumerate(schema) if kind in ("INT64", "FLOAT64")]
    for line, row in enumerate(rows, start=2):
        if len(row) != len(schema):
            raise ValueError(f"{Path(path).name}, line {line}: {len(row)} fields, expected {len(schema)}")
        for i in numeric:
            number(row[i], where=f"{Path(path).name}, line {line}, {schema[i][0]}")
    check_unique(rows, key=key, label=f"{Path(path).name} {', '.join(schema[i][0] for i in key)}")
    return rows


def check_known_centres(centres: list[list[str]], others: dict[str, list[list[str]]]) -> None:
    known = {row[0] for row in centres}
    for name, rows in others.items():
        unknown = sorted({row[0] for row in rows} - known)
        if unknown:
            raise ValueError(f"{name}: {len(unknown)} retail centre ids not in the boundaries, such as {unknown[0]}")


def edition() -> str:
    return EDITION


def load(client, workdir: Path, data: Path = DATA) -> dict[str, int]:
    tables = {}
    for file, table, schema, key, expected in FILES:
        tables[table] = (data / file, schema, read(data / file, schema, key=key, expected=expected))
    check_known_centres(tables["cdrc_retail_centres"][2],
                        {t: tables[t][2] for t in ("cdrc_typology", "cdrc_indicators", "cdrc_output_area_lookup")})
    return {table: replace_table(client, table, path, schema, skip_leading_rows=1) for table, (path, schema, _) in tables.items()}
