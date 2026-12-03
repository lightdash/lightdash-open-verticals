"""US private construction spending by kind of building, monthly from January 1993, from the Census Bureau.

Census publishes the value of construction put in place each month as two spreadsheets for private construction:
one as spent in the month, not seasonally adjusted (`privtime.xlsx`), and one seasonally adjusted at an annual rate
(`privsatime.xlsx`). Each has one row per month and one column per kind of building, including data centres
(from January 2014), electric power and computer, electronic and electrical factories. The construction spending API
stops at the top-level kinds, so data centres are only in these files.

Raw columns: `month, category, category_order, value_millions_usd, annual_rate_millions_usd, release_status`. One row
per month and kind of building with a figure. `category` is the column heading with footnote numbers and stray line
breaks removed. `category_order` is the column's position, which keeps the publisher's order (each total comes before
its parts). `release_status` is `preliminary` or `revised` for the months Census marks `p` or `r`.

Edition: the newest month in the files. Census revises the latest months with every release, so the whole series is
reloaded each time.

Guards: both files must hold the same months and kinds of building, every month from January 1993 to the newest must
be present, the data centre column must be there, and every figure must be a whole number.

Licence: US government work, in the public domain. Census asks to be cited as the source.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, check_unique
from loaders.sources.http import BROWSER_HEADERS, download

BASE = "https://www.census.gov/construction/c30/xlsx/"
NOT_ADJUSTED, ANNUAL_RATE = "privtime.xlsx", "privsatime.xlsx"
TABLE = "census_construction"
SCHEMA: Schema = [
    ("month", "DATE"), ("category", "STRING"), ("category_order", "INT64"), ("value_millions_usd", "INT64"),
    ("annual_rate_millions_usd", "INT64"), ("release_status", "STRING"),
]
FIRST_MONTH = (1993, 1)
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
STATUS = {"p": "preliminary", "r": "revised", "": ""}
REQUIRED = ("Total private construction", "Data center", "Electric", "Computer/electronic/electrical")
MONTH_LABEL = re.compile(r"([A-Z][a-z]{2})-(\d{2})([pr]?)")


def clean_heading(text: str) -> str:
    """`'Total\\n_x000D_Private Construction1'` becomes `'Total private construction'`; footnote digits go."""
    text = text.replace("_x000D_", " ").replace("\n", " ")
    text = re.sub(r"\s*/\s*", "/", text)
    text = re.sub(r"(?<=[A-Za-z)])\d+$", "", text.strip())
    text = re.sub(r"\s+", " ", text).strip()
    return text[0] + text[1:].lower() if text.startswith("Total") else text


def parse_month(label: str) -> tuple[date, str]:
    """`'Oct-26p'` becomes (2026-10-01, 'preliminary'). Years 93 to 99 are the 1990s."""
    match = MONTH_LABEL.fullmatch(label.strip())
    if not match:
        raise ValueError(f"{label!r} is not a month label like 'Oct-26'")
    name, year, flag = match.groups()
    year = int(year)
    return date(1900 + year if year >= 90 else 2000 + year, MONTHS[name], 1), STATUS[flag]


def read_sheet(rows: list[tuple]) -> tuple[list[str], dict[date, tuple[str, dict[str, int]]]]:
    """The headings and, for each month, its release status and figures (millions of dollars) by heading."""
    at = next((i for i, row in enumerate(rows) if row and row[0] == "Date"), None)
    if at is None:
        raise ValueError("no 'Date' heading row")
    headings = [clean_heading(str(h)) for h in rows[at][1:] if h]
    months: dict[date, tuple[str, dict[str, int]]] = {}
    for row in rows[at + 1:]:
        if not row or not isinstance(row[0], str) or not MONTH_LABEL.fullmatch(row[0].strip()):
            continue
        month, status = parse_month(row[0])
        figures = {}
        for heading, cell in zip(headings, row[1:]):
            if cell in (None, ""):
                continue
            if not isinstance(cell, int):
                raise ValueError(f"{row[0]}, {heading}: {cell!r} is not a whole number")
            figures[heading] = cell
        months[month] = (status, figures)
    return headings, months


def combine(plain: tuple, rate: tuple) -> list[list]:
    """Raw rows from the not adjusted and annual rate sheets, which must agree on headings and months."""
    headings, months = plain
    rate_headings, rate_months = rate
    if headings != rate_headings:
        raise ValueError("the two files have different kinds of building")
    if set(months) != set(rate_months):
        raise ValueError("the two files cover different months")
    missing = [h for h in REQUIRED if h not in headings]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    order = {h: i for i, h in enumerate(headings, 1)}
    out = []
    for month in sorted(months):
        status, figures = months[month]
        rates = rate_months[month][1]
        for heading in headings:
            if heading in figures or heading in rates:
                out.append([month.isoformat(), heading, order[heading], figures.get(heading, ""), rates.get(heading, ""), status])
    return out


def check_months(rows: list[list]) -> None:
    numbers = sorted({int(r[0][:4]) * 12 + int(r[0][5:7]) - 1 for r in rows})
    check_periods(numbers, noun="month", show=lambda n: f"{n // 12}-{n % 12 + 1:02d}",
                  first=FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1)


def _read(workdir: Path, name: str) -> tuple:
    from openpyxl import load_workbook

    file = download(BASE + name, Path(workdir) / name, headers=BROWSER_HEADERS)
    sheet = load_workbook(file, read_only=True).worksheets[0]
    return read_sheet(list(sheet.iter_rows(values_only=True)))


def edition() -> str:
    import tempfile

    with tempfile.TemporaryDirectory() as workdir:
        _, months = _read(Path(workdir), NOT_ADJUSTED)
    return max(months).strftime("%Y-%m")


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    rows = combine(_read(workdir, NOT_ADJUSTED), _read(workdir, ANNUAL_RATE))
    check_unique(rows, key=(0, 1), label="month, kind of building")
    check_months(rows)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
