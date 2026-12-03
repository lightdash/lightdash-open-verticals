"""Northern Ireland annual house price statistics by council, from Land & Property Services via Open Data NI.

"Northern Ireland Annual Descriptive House Price Statistics (LGD Level)" (data.gov.uk package
`northern-ireland-annual-descriptive-house-price-statistics-lgd-level`, files on `admin.opendatani.gov.uk`) publishes,
for each of the eleven councils, the number of verified residential sales in each calendar year from 2005 and their
minimum, lower quartile, median, mean, upper quartile and maximum price. Land & Property Services builds it from the
stamp duty returns HMRC passes on, matched to its valuation list. Each council has a file per kind of sale (all sales,
new or resold, urban or rural, and four property types); only the eleven "All Sales in <council> Council" files are
loaded. Each has the header `District, SaleYr, Type, LGD_VerifiedSales, Reporting_MinPrice, Reporting_LQPrice,
Reporting_MedianPrice, Reporting_MeanPrice, Reporting_UQPrice, Reporting_MaxPrice` and one row per year.

Raw columns: `area_code, area_name, year, sales, min_price, lower_quartile_price, median_price, mean_price,
upper_quartile_price, max_price`, one row per council and year. Councils are coded through `ni_councils`.

Edition: the newest `last_modified` of the eleven files on data.gov.uk.

Guards: exactly eleven files, each council once, the header, `Type` always `All Sales`, plain numbers, no repeated
(council, year), every council covering the same consecutive years from 2005, and prices in order (minimum <= lower
quartile <= median <= upper quartile <= maximum).

Licence: Open Government Licence v3.0 (stated on data.gov.uk). Attribution: Land & Property Services, Department of
Finance (Northern Ireland).
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import ni_councils, portals

PACKAGE = "northern-ireland-annual-descriptive-house-price-statistics-lgd-level"
TABLE = "ni_house_prices"
HEADER = ["District", "SaleYr", "Type", "LGD_VerifiedSales", "Reporting_MinPrice", "Reporting_LQPrice",
          "Reporting_MedianPrice", "Reporting_MeanPrice", "Reporting_UQPrice", "Reporting_MaxPrice"]
COLUMNS = ["area_code", "area_name", "year", "sales", "min_price", "lower_quartile_price", "median_price", "mean_price",
           "upper_quartile_price", "max_price"]
SCHEMA = [(c, "STRING" if c.startswith("area_") else "INT64" if c in ("year", "sales") else "FLOAT64") for c in COLUMNS]
FIRST_YEAR = 2005


def files(resources: list[dict]) -> list[dict]:
    """The eleven all-sales files, one per council."""
    chosen = [portals.ckan_pick(resources, f"All Sales in {name} Council", package=PACKAGE) for name in ni_councils.CODES]
    return chosen


def edition() -> str:
    return max(f["last_modified"] for f in files(portals.ckan_resources(PACKAGE)))


def parse(text: str, *, where: str) -> list[list[str]]:
    reader = csv.reader(io.StringIO(text))
    checks.check_header([h.strip() for h in next(reader, [])], HEADER, where=where)
    out = []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(HEADER):
            raise ValueError(f"{where}: a line has {len(row)} cells, expected {len(HEADER)}: {row[:3]}")
        district, year, kind, *figures = (cell.strip() for cell in row)
        if kind != "All Sales":
            raise ValueError(f"{where}: Type is {kind!r}, expected 'All Sales'")
        code, name = ni_councils.code_for(district)
        if not year.isdigit():
            raise ValueError(f"{where}: {year!r} is not a year")
        figures = [checks.number(f, where=f"{where} {year}") for f in figures]
        if any(f == "" for f in figures):
            raise ValueError(f"{where} {year}: a blank figure")
        prices = [float(f) for f in figures[1:]]
        low, lq, median, mean, uq, high = prices
        if not low <= lq <= median <= uq <= high:
            raise ValueError(f"{where} {year}: prices out of order {prices}")
        out.append([code, name, year, *figures])
    return out


def check(rows: list[list[str]]) -> None:
    checks.check_unique(rows, key=(0, 2), label="council, year")
    years_by_council: dict[str, list[int]] = {}
    for row in rows:
        years_by_council.setdefault(row[0], []).append(int(row[2]))
    if len(years_by_council) != len(ni_councils.CODES):
        raise ValueError(f"{len(years_by_council)} councils, expected {len(ni_councils.CODES)}")
    spans = {tuple(sorted(years)) for years in years_by_council.values()}
    if len(spans) != 1:
        raise ValueError("the councils cover different years")
    checks.check_periods(list(spans.pop()), noun="year", show=str, first=FIRST_YEAR)


def load(client, workdir: Path) -> dict[str, int]:
    rows = []
    for file in files(portals.ckan_resources(PACKAGE)):
        rows += parse(portals.get_text(file["url"]), where=file["name"])
    check(rows)
    target = write_csv([COLUMNS, *rows], Path(workdir) / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
