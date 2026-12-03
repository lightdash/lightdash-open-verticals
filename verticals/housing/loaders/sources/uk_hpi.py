"""UK House Price Index full file from HM Land Registry and ONS.

One CSV per monthly release, named for the month it covers, published about
seven weeks later. Each release revises the previous twelve months, so the
table is replaced in full.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.sources import hpi_files, http

URL = "https://publicdata.landregistry.gov.uk/market-trend-data/house-price-index-data/UK-HPI-full-file-{month}.csv"
TABLE = "uk_hpi"
TEXT_COLUMNS = {"date", "region_name", "area_code"}


def _today() -> date:
    return date.today()


def edition(today: date | None = None) -> str:
    """The newest month with a published file, looking back six months."""
    return hpi_files.newest_month(URL, today or _today(), what="UK House Price Index")


def normalise_header(header: list[str]) -> list[str]:
    names = []
    for raw in header:
        name = raw.strip().replace("%", "Pct")
        name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)       # averagePrice -> average_Price
        name = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "_", name)     # FTBPrice -> FTB_Price
        name = re.sub(r"(?<=[A-Za-z])(?=\d)", "_", name)          # Detached1m -> Detached_1m
        name = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_").lower()
        names.append(f"all_{name}" if name[0].isdigit() else name)
    return names


def schema_for(columns: list[str]) -> Schema:
    return [(c, "STRING" if c in TEXT_COLUMNS else "FLOAT64") for c in columns]


def load(client, workdir: Path) -> dict[str, int]:
    month = edition(_today())
    file = http.download(URL.format(month=month), workdir / "uk_hpi.csv")
    with file.open(newline="", encoding="utf-8-sig") as handle:
        columns = normalise_header(next(csv.reader(handle)))
    return {TABLE: replace_table(client, TABLE, file, schema_for(columns), skip_leading_rows=1)}
