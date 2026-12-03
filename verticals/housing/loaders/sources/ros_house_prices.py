"""Registers of Scotland residential property sales and prices, by council area and year, from data.gov.scot.

The dataset "House Prices - Residential Properties Sales and Price" (data.gov.scot, slug
`house_prices___residential_properties_sales_and_price`) counts every market value residential sale in Scotland by the
date it was registered with Registers of Scotland, and gives the lower quartile, mean, median and upper quartile price.
It is one long CSV (about 85 MB) with the columns `GeographyCode, GeographyName, GeographyType, DateCode, Measurement,
Units, Value, Sales`, covering data zones, intermediate zones, wards, constituencies, health boards, island regions,
the 32 council areas (`S12`) and Scotland (`S92000003`), one calendar year per `DateCode` (2004 to 2023 in the
September 2026 edition). Areas with fewer than five sales have their prices suppressed (the row is absent).

Only council areas and Scotland are loaded: the smaller areas do not join to anything else in the project. Registers
of Scotland sells sale-by-sale data under licence; it is not used.

Raw columns: `area_code, area_name, area_level, year, measure, value`, one row per area, year and measure.
`area_level` is `council` or `country`; `measure` is `sales`, `lower_quartile_price`, `mean_price`, `median_price` or
`upper_quartile_price`. Prices are pounds (the mean has decimals); sales are a count.

Edition: the dataset page's `Date updated`.

Guards: the header, every row's `Measurement` and `Units` known, plain numbers, no repeated (area, year, measure), 32
council areas and Scotland each year with a sales count, consecutive years from 2004, and the councils' sales adding
up to Scotland's.

Licence: Open Government Licence v3.0 (stated on the dataset page). Attribution: Registers of Scotland.
"""

from __future__ import annotations

import csv
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import http, portals

SLUG = "house_prices___residential_properties_sales_and_price"
TABLE = "ros_house_prices"
HEADER = ["GeographyCode", "GeographyName", "GeographyType", "DateCode", "Measurement", "Units", "Value", "Sales"]
COLUMNS = ["area_code", "area_name", "area_level", "year", "measure", "value"]
SCHEMA = [("area_code", "STRING"), ("area_name", "STRING"), ("area_level", "STRING"), ("year", "INT64"),
          ("measure", "STRING"), ("value", "FLOAT64")]
LEVELS = {"Council Areas": "council", "Country": "country"}
MEASURES = {
    ("Count", "Number of sales"): "sales",
    ("Lower Quartile", "Pounds (GBP)"): "lower_quartile_price",
    ("Mean", "Pounds (GBP)"): "mean_price",
    ("Median", "Pounds (GBP)"): "median_price",
    ("Upper Quartile", "Pounds (GBP)"): "upper_quartile_price",
}
COUNCILS = 32
SCOTLAND = "S92000003"
FIRST_YEAR = 2004


def edition() -> str:
    return portals.scot_updated(portals.scot_page(SLUG), SLUG)


def parse(lines) -> list[list[str]]:
    """Council area and Scotland rows of the CSV, as raw rows."""
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=SLUG)
    out = []
    for row in reader:
        if len(row) != len(HEADER):
            raise ValueError(f"{SLUG}: a line has {len(row)} cells, expected {len(HEADER)}: {row[:4]}")
        code, name, kind, year, measurement, units, value, _ = row
        if kind not in LEVELS:
            continue
        measure = MEASURES.get((measurement, units))
        if measure is None:
            raise ValueError(f"{SLUG}: unknown measurement {measurement!r} in {units!r}")
        where = f"{code} {year} {measure}"
        if not year.isdigit():
            raise ValueError(f"{where}: {year!r} is not a year")
        if not value:
            raise ValueError(f"{where}: blank value")
        out.append([code, name, LEVELS[kind], year, measure, checks.number(value, where=where)])
    return out


def check(rows: list[list[str]]) -> None:
    checks.check_unique(rows, key=(0, 3, 4), label="area, year, measure")
    years = sorted({int(r[3]) for r in rows})
    checks.check_periods(years, noun="year", show=str, first=FIRST_YEAR)
    sales = {(r[0], int(r[3])): float(r[5]) for r in rows if r[4] == "sales"}
    for year in years:
        councils = {code: n for (code, y), n in sales.items() if y == year and code.startswith("S12")}
        if len(councils) != COUNCILS:
            raise ValueError(f"{year}: {len(councils)} council areas with a sales count, expected {COUNCILS}")
        if (SCOTLAND, year) not in sales:
            raise ValueError(f"{year}: no sales count for Scotland")
        if sum(councils.values()) != sales[(SCOTLAND, year)]:
            raise ValueError(f"{year}: councils' sales add up to {sum(councils.values()):,.0f}, "
                             f"Scotland's are {sales[(SCOTLAND, year)]:,.0f}")


def load(client, workdir: Path) -> dict[str, int]:
    url = portals.scot_download_url(portals.scot_page(SLUG), SLUG)
    file = http.download(url, workdir / f"{TABLE}.download.csv", headers=http.BROWSER_HEADERS)
    with file.open(newline="", encoding="utf-8-sig") as handle:
        rows = parse(handle)
    check(rows)
    target = write_csv([COLUMNS, *rows], workdir / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
