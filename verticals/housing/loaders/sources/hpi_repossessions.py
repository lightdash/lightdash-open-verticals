"""UK House Price Index repossession sales, from HM Land Registry.

One small CSV per monthly release on the same server as the full file in `uk_hpi.py`, named `Repossession-{YYYY-MM}.csv`.
The newest file is found with the shared month probe in `hpi_files.py` (404 means not published yet, anything else raises).

The month in the file name is the release month, not the last month of data. The file named `2026-09` ends at July 2026,
two months earlier, and each release adds one month. The load therefore raises only if the newest month in the data is more
than four months before the edition month, which leaves room for that normal gap and catches an old file under a new name.

Layout (ASCII, CRLF, header on row 1, no title or footer rows, about 1,350 rows), long, one row per month and area:

  date          DD/MM/YYYY, always the first of the month; kept as published, like `uk_hpi`
  RegionName    area name, loaded as `region_name`
  AreaCode      9-character ONS code, loaded as `area_code`
  SalesVolume   whole number of repossession sales, loaded as `sales_volume`

Eleven areas only, every month: the nine English regions (E12), England (E92000001) and Wales (W92000004). There are no
local authorities and nothing for Scotland or Northern Ireland. The England row is a country total, so a sum over all areas
double counts; sum the regions or use England alone.

Guards: header checked by position, every row the header's width, dates on the first of a month, whole-number volumes (a
blank is kept empty, never zero), months without a gap, every month holding the same areas, at least nine English regions,
no repeated (date, area code), and the stale-file rule above. Nothing is replaced until all of them pass.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_minimum, check_periods, check_unique
from loaders.sources import hpi_files, http

URL = "https://publicdata.landregistry.gov.uk/market-trend-data/house-price-index-data/Repossession-{month}.csv"
TABLE = "hpi_repossessions"
HEADER = ["date", "RegionName", "AreaCode", "SalesVolume"]
SCHEMA: Schema = [("date", "STRING"), ("region_name", "STRING"), ("area_code", "STRING"), ("sales_volume", "INT64")]
AREAS_PER_MONTH = 11
STALE_AFTER_MONTHS = 4
_DATE = re.compile(r"01/([0-9]{2})/([0-9]{4})")


def _today() -> date:
    return date.today()


def edition() -> str:
    return hpi_files.newest_month(URL, _today(), what="UK House Price Index repossession")


def _month_number(month: str) -> int:
    year, number = month.split("-")
    return int(year) * 12 + int(number) - 1


def _show(number: int) -> str:
    return f"{number // 12:04d}-{number % 12 + 1:02d}"


def read_repossessions(lines, *, edition: str) -> list[list[str]]:
    """Check every row of the file and return the rows without the header."""
    reader = csv.reader(lines)
    header = [cell.strip().lstrip("﻿") for cell in next(reader, [])]
    for position, expected in enumerate(HEADER):
        found = header[position] if position < len(header) else None
        if found != expected:
            raise ValueError(f"repossession file: column {position + 1} should be {expected}, found {found}")
    if len(header) != len(HEADER):
        raise ValueError(f"repossession file: header has {len(header)} columns, expected {len(HEADER)}")

    rows, months = [], []
    for row in reader:
        if not row:
            continue
        where = f"repossession file line {reader.line_num}"
        if len(row) != len(HEADER):
            raise ValueError(f"{where} has {len(row)} cells, the header has {len(HEADER)}")
        match = _DATE.fullmatch(row[0])
        if not match or not 1 <= int(match.group(1)) <= 12:
            raise ValueError(f"{where}: date {row[0]!r} is not the first of a month (DD/MM/YYYY)")
        if row[3] and not re.fullmatch(r"[0-9]+", row[3]):
            raise ValueError(f"{where}: SalesVolume {row[3]!r} is not a whole number")
        rows.append(row)
        months.append(int(match.group(2)) * 12 + int(match.group(1)) - 1)
    if not rows:
        raise ValueError("repossession file holds no data rows")

    check_periods(months, noun="month", show=_show)
    check_unique(rows, key=[0, 2], label="date, area code")
    areas_by_month: dict[int, set[str]] = {}
    for row, month in zip(rows, months):
        areas_by_month.setdefault(month, set()).add(row[2])
    for month, areas in sorted(areas_by_month.items()):
        if len(areas) != AREAS_PER_MONTH:
            raise ValueError(f"repossession file: {_show(month)} has {len(areas)} areas, expected {AREAS_PER_MONTH}")
    check_minimum(areas_by_month[max(months)], r"E12\d{6}", minimum=9, where="repossession file", what="region")
    newest = max(months)
    if newest < _month_number(edition) - STALE_AFTER_MONTHS:
        raise ValueError(f"newest month {_show(newest)} is more than four months before the edition month {edition}")
    return rows


def load(client, workdir: Path) -> dict[str, int]:
    month = edition()
    file = http.download(URL.format(month=month), workdir / "hpi_repossessions.csv")
    with file.open(newline="", encoding="utf-8-sig") as handle:
        read_repossessions(handle, edition=month)
    return {TABLE: replace_table(client, TABLE, file, SCHEMA, skip_leading_rows=1)}
