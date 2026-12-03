"""ONS retail sales in pounds, not seasonally adjusted: average weekly sales by sector, monthly from 1986.

The workbook "Retail Sales Index - Pounds Data" holds one sheet per measure. One is loaded: `ValNSAWD`, which gives
average weekly sales in thousands of pounds for about fifty sectors (the totals, the main groups and the detailed
sectors, some split into large and small businesses) and the number of weeks in each reporting month. The parser also
reads the summary sheets, which have a row of codes and a row of units under the header.

ONS months are reporting periods of four or five weeks, not calendar months, so a month's total depends on its length.
That is why the weekly average is loaded: it is the only figure that compares one month with another fairly. A month's
total is the weekly average times the weeks.

Raw columns: `sheet, sector, sector_code, month_label, month_start, weeks, value_thousands`. One row per sheet, sector
and month that has a value. Sector names are as published with the `[Note n]` markers removed; the detailed sheet
carries no sector codes, so `sector_code` is blank.

Edition: the publication date on the cover sheet.

Guards: each sheet must have a `Time Period` header, every month a week count, every filled cell a plain number, and
each sheet at least 400 months. The newest month must be within two months of the publication date, so an old workbook
under a new date stops the load. ONS normally publishes a month three weeks after it ends; two months allows for a
delayed release.

Licence: Open Government Licence v3.0.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_minimum, number
from loaders.sources import http

URL = ("https://www.ons.gov.uk/file?uri=/businessindustryandtrade/retailindustry/datasets/"
       "poundsdatatotalretailsales/current/poundsdata.xlsx")
TABLE = "ons_pounds_values"
SCHEMA: Schema = [("sheet", "STRING"), ("sector", "STRING"), ("sector_code", "STRING"), ("month_label", "STRING"),
                  ("month_start", "DATE"), ("weeks", "INT64"), ("value_thousands", "FLOAT64")]
SHEETS = ("ValNSAWD",)
MINIMUM_MONTHS = 400
STALE_AFTER_MONTHS = 2

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_PERIOD = re.compile(r"(\d{4})([A-Z]{3})")
_NOTE = re.compile(r"\s*\[Note \d+\]")
_PUBLISHED = re.compile(r"published at .*?(\d{1,2} [A-Z][a-z]+ \d{4})")
_NO_DATA = {"", "[x]", "[c]", "[z]"}
# Columns that are not sectors: each month's share of the year, and the yearly totals written beside December.
_NOT_A_SECTOR = ("Month as a %", "Total Annual Sales", "Total Average Weekly Sales")


def _text(cell) -> str:
    return "" if cell is None else str(cell).strip()


def _plain(cell) -> str:
    """A number cell as text, with whole numbers written without a trailing `.0`."""
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return _text(cell)


def parse_sheet(rows: Iterable[tuple], sheet: str) -> list[list[str]]:
    """Long rows `[sheet, sector, sector_code, month_label, month_start, weeks, value_thousands]` for one sheet."""
    rows = [tuple(row) for row in rows]
    header_at = next((i for i, row in enumerate(rows) if "Time Period" in [_text(c) for c in row[:2]]), None)
    if header_at is None:
        raise ValueError(f"{sheet}: no 'Time Period' header row")
    header = [_text(c) for c in rows[header_at]]
    period_at = header.index("Time Period")
    weeks_at = next((i for i, name in enumerate(header) if name.startswith("Number of Weeks")), None)
    if weeks_at is None:
        raise ValueError(f"{sheet}: no 'Number of Weeks' column")
    sectors = {i: _NOTE.sub("", name) for i, name in enumerate(header)
               if name and i not in (period_at, weeks_at) and not name.startswith(_NOT_A_SECTOR)}

    codes: dict[int, str] = {}
    out = []
    for row in rows[header_at + 1:]:
        label = _text(row[period_at]) if len(row) > period_at else ""
        if label == "Agg/SIC":
            codes = {i: re.sub(r"\s+", "", _text(c)).upper() for i, c in enumerate(row)}
            continue
        match = _PERIOD.fullmatch(label)
        if not match or match.group(2) not in MONTHS:
            continue
        weeks = _plain(row[weeks_at])
        if weeks not in ("4", "5"):
            raise ValueError(f"{sheet}, {label}: the number of weeks is {weeks!r}, expected 4 or 5")
        start = f"{match.group(1)}-{MONTHS.index(match.group(2)) + 1:02d}-01"
        for i, sector in sectors.items():
            value = _plain(row[i]) if i < len(row) else ""
            if value in _NO_DATA:
                continue
            number(value, where=f"{sheet}, {label}, {sector!r}")
            out.append([sheet, sector, codes.get(i, ""), label, start, weeks, value])
    return out


def published_date(cover_rows: Iterable[tuple]) -> str:
    """The workbook's publication date as `YYYY-MM-DD`, from its cover sheet."""
    for row in cover_rows:
        for cell in row:
            match = _PUBLISHED.search(_text(cell))
            if match:
                return datetime.strptime(match.group(1), "%d %B %Y").date().isoformat()
    raise ValueError("the cover sheet has no publication date")


def check_newest_month(rows: list[list[str]], published: str) -> None:
    """Raise if the newest month in `rows` is more than `STALE_AFTER_MONTHS` before the `published` date."""
    newest = max(row[4] for row in rows)
    newest_number = int(newest[:4]) * 12 + int(newest[5:7]) - 1
    floor = int(published[:4]) * 12 + int(published[5:7]) - 1 - STALE_AFTER_MONTHS
    if newest_number < floor:
        raise ValueError(f"newest month {newest[:7]} is more than {STALE_AFTER_MONTHS} months before the release date "
                         f"{published}; the workbook looks out of date")


def _workbook(workdir: Path):
    import openpyxl

    file = http.download(URL, Path(workdir) / "poundsdata.xlsx", headers=http.BROWSER_HEADERS)
    return openpyxl.load_workbook(file, read_only=True, data_only=True)


def edition() -> str:
    import tempfile

    with tempfile.TemporaryDirectory(prefix="ons_retail_pounds-") as workdir:
        book = _workbook(Path(workdir))
        try:
            return published_date(book["Cover Sheet"].iter_rows(values_only=True))
        finally:
            book.close()


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    book = _workbook(workdir)
    try:
        published = published_date(book["Cover Sheet"].iter_rows(values_only=True))
        rows = []
        for sheet in SHEETS:
            parsed = parse_sheet(book[sheet].iter_rows(values_only=True), sheet)
            check_minimum(sorted({row[3] for row in parsed}), r"\d{4}[A-Z]{3}", minimum=MINIMUM_MONTHS,
                          where=sheet, what="month")
            rows.extend(parsed)
    finally:
        book.close()
    check_newest_month(rows, published)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
