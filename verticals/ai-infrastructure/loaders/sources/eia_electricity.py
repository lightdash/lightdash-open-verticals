"""Electricity sold to homes and businesses in each US state, monthly from January 2010, from the EIA.

The US Energy Information Administration's survey of electricity sales (form EIA-861M) is published as one
spreadsheet, `sales_revenue.xlsx`, with no key. Its `Monthly-States` sheet has one row per month and state (the 50
states and the District of Columbia) and, for each sector (residential, commercial, industrial, transportation and
the total of all four), the revenue in thousands of dollars, the electricity sold in megawatt hours, the number of
customers and the average price in cents per kilowatt hour. Data centres are commercial customers, so commercial
electricity is where their growth shows. The newest months are `Preliminary` and are revised later; earlier months
are `Final`.

Raw columns: `month, state_code, data_status, sector, revenue_thousand_usd, sales_mwh, customers,
price_cents_per_kwh`. One row per month, state and sector. `sector` is the sheet's heading in lower case.

Edition: the newest month in the file. EIA revises recent months with each release, so the whole sheet is reloaded.

Guards: the sheet and its three heading rows must be as expected, all 51 states must appear in every month, every
month from January 2010 to the newest must be there, and every figure must be a number.

Licence: US government work, in the public domain. Cite the US Energy Information Administration as the source.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, check_unique
from loaders.sources.http import download

URL = "https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx"
SHEET = "Monthly-States"
TABLE = "eia_electricity_sales"
SCHEMA: Schema = [
    ("month", "DATE"), ("state_code", "STRING"), ("data_status", "STRING"), ("sector", "STRING"),
    ("revenue_thousand_usd", "FLOAT64"), ("sales_mwh", "FLOAT64"), ("customers", "INT64"),
    ("price_cents_per_kwh", "FLOAT64"),
]
LEADING = ("Year", "Month", "State", "Data Status")
MEASURES = ("Revenue", "Sales", "Customers", "Price")
SECTORS = ("residential", "commercial", "industrial", "transportation", "total")
STATES = 51
FIRST_MONTH = (2010, 1)


def read_sheet(rows: list[tuple]) -> list[list]:
    """Raw rows from the sheet's rows as openpyxl gives them: three heading rows, the months, then footnotes."""
    if len(rows) < 4:
        raise ValueError("the sheet has no data")
    sector_row, measure_row, label_row = rows[0], rows[1], rows[2]
    if tuple(label_row[:4]) != LEADING:
        raise ValueError(f"unexpected leading headings: {label_row[:4]}")
    columns = []  # (position, sector, measure)
    sector = None
    for position in range(4, len(measure_row)):
        if sector_row[position]:
            sector = str(sector_row[position]).strip().lower()
        if measure_row[position]:
            columns.append((position, sector, str(measure_row[position]).strip()))
    found = {}
    for position, sector, measure in columns:
        found.setdefault(sector, []).append(measure)
    if tuple(found) != SECTORS or any(tuple(m) != MEASURES for m in found.values()):
        raise ValueError(f"unexpected sectors or measures: {found}")
    out = []
    for row in rows[3:]:
        if not isinstance(row[0], int):
            continue  # footnotes
        year, month, state, status = row[:4]
        where = f"{year}-{month:02d} {state}"
        for i, sector in enumerate(SECTORS):
            values = [row[position] for position, s, _ in columns if s == sector]
            for value in values:
                if value is not None and not isinstance(value, (int, float)):
                    raise ValueError(f"{where} {sector}: {value!r} is not a number")
            revenue, sales, customers, price = values
            if customers is not None and float(customers) != int(customers):
                raise ValueError(f"{where} {sector}: {customers!r} customers is not a whole number")
            out.append([date(year, month, 1).isoformat(), state, status, sector, _blank(revenue), _blank(sales),
                        "" if customers is None else int(customers), _blank(price)])
    return out


def _blank(value):
    return "" if value is None else value


def check_coverage(rows: list[list]) -> None:
    by_month: dict[str, set[str]] = {}
    for r in rows:
        by_month.setdefault(r[0], set()).add(r[1])
    short = {m: len(s) for m, s in by_month.items() if len(s) != STATES}
    if short:
        raise ValueError(f"months without all {STATES} states: {dict(sorted(short.items())[:5])}")
    numbers = [int(m[:4]) * 12 + int(m[5:7]) - 1 for m in by_month]
    check_periods(numbers, noun="month", show=lambda n: f"{n // 12}-{n % 12 + 1:02d}",
                  first=FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1)


def _read(workdir: Path) -> list[list]:
    from openpyxl import load_workbook

    # No browser User-Agent here: eia.gov answers 403 Forbidden to a script that says it is a browser, and serves
    # the file to one that says what it is (the default python-requests User-Agent).
    file = download(URL, Path(workdir) / "sales_revenue.xlsx")
    sheet = load_workbook(file, read_only=True)[SHEET]
    return read_sheet(list(sheet.iter_rows(values_only=True)))


def edition() -> str:
    import tempfile

    with tempfile.TemporaryDirectory() as workdir:
        return max(r[0] for r in _read(Path(workdir)))[:7]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    rows = _read(workdir)
    check_unique(rows, key=(0, 1, 3), label="month, state, sector")
    check_coverage(rows)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
