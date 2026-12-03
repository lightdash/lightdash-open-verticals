"""UCI Online Retail II: every invoice line of a UK online giftware retailer, 1 December 2009 to 9 December 2011.

The download is a zip holding one workbook with two sheets, `Year 2009-2010` and `Year 2010-2011`, about 1.07 million
rows between them. Every row of both sheets is loaded as published.

Raw columns: `sheet, row_number, invoice, stock_code, description, quantity, invoice_date, price, customer_id, country`.
`row_number` counts data rows within the sheet from 1. Invoice numbers and stock codes are text: a cancelled invoice
starts with `C` and many stock codes end in a letter. Customer ids lose the `.0` the workbook gives them; a blank stays
blank.

Things the models deal with, not this loader:
- The two sheets overlap: both hold 1 to 9 December 2010.
- Cancellations, rows with no customer, zero and negative prices.
- Stock codes that are not products, such as postage and bank charges.

Edition: fixed, because the file does not change. It loads once and is skipped after that; use `FORCE=1` to reload.

Guards: each sheet must have the expected header and at least 500,000 rows.

Licence: Creative Commons Attribution 4.0 International (CC BY 4.0). Chen, D. (2012). Online Retail II. UCI Machine
Learning Repository. https://doi.org/10.24432/C5CG6D.
"""

from __future__ import annotations

import csv
import zipfile
from collections.abc import Iterable, Iterator
from datetime import datetime
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.sources import http

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
WORKBOOK = "online_retail_II.xlsx"
TABLE = "uci_invoice_lines"
SCHEMA: Schema = [("sheet", "STRING"), ("row_number", "INT64"), ("invoice", "STRING"), ("stock_code", "STRING"),
                  ("description", "STRING"), ("quantity", "INT64"), ("invoice_date", "TIMESTAMP"), ("price", "FLOAT64"),
                  ("customer_id", "STRING"), ("country", "STRING")]
SHEETS = ("Year 2009-2010", "Year 2010-2011")
HEADER = ("Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country")
MINIMUM_ROWS = 500_000
EDITION = "static-2023-05-22"


def _text(cell) -> str:
    """A cell as text. Whole numbers, which the workbook often stores as floats, lose their `.0`."""
    if cell is None:
        return ""
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return str(cell).strip() if isinstance(cell, str) else str(cell)


def rows_from_sheet(rows: Iterable[tuple], sheet: str) -> Iterator[list[str]]:
    """Raw rows for one sheet, in sheet order, numbered from 1."""
    rows = iter(rows)
    header = tuple(_text(c) for c in next(rows, ())[:len(HEADER)])
    if header != HEADER:
        raise ValueError(f"{sheet}: unexpected header {header}")
    for row_number, row in enumerate(rows, start=1):
        invoice, stock_code, description, quantity, invoice_date, price, customer_id, country = row[:len(HEADER)]
        where = f"{sheet}, row {row_number}"
        if isinstance(quantity, bool) or not isinstance(quantity, (int, float)) or int(quantity) != quantity:
            raise ValueError(f"{where}: quantity {quantity!r} is not a whole number")
        if not isinstance(invoice_date, datetime):
            raise ValueError(f"{where}: invoice date {invoice_date!r} is not a date")
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            raise ValueError(f"{where}: price {price!r} is not a number")
        yield [sheet, str(row_number), _text(invoice), _text(stock_code), _text(description), str(int(quantity)),
               invoice_date.strftime("%Y-%m-%d %H:%M:%S"), repr(float(price)), _text(customer_id), _text(country)]


def edition() -> str:
    return EDITION


def load(client, workdir: Path) -> dict[str, int]:
    import openpyxl

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    archive = http.download(URL, workdir / "online_retail_ii.zip")
    with zipfile.ZipFile(archive) as bundle:
        bundle.extract(WORKBOOK, workdir)
    book = openpyxl.load_workbook(workdir / WORKBOOK, read_only=True, data_only=True)
    target = workdir / f"{TABLE}.csv"
    try:
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            for sheet in SHEETS:
                count = 0
                for row in rows_from_sheet(book[sheet].iter_rows(values_only=True), sheet):
                    writer.writerow(row)
                    count += 1
                if count < MINIMUM_ROWS:
                    raise ValueError(f"{sheet}: only {count} rows, expected at least {MINIMUM_ROWS}; the file looks truncated")
    finally:
        book.close()
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
