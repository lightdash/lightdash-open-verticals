"""ONS UK spending on Revolut debit cards: daily spending indices by category, by age and the share spent online.

ONS publishes a new workbook about every two weeks, under a file name that carries its publication date, inside a
yearly edition. The dataset's landing page links each edition's newest file; the loader takes the newest of those.

Three sheets are loaded, each a 7-day rolling average of daily card spending per Revolut account, not seasonally
adjusted, from 1 January 2020:

- `category`: ten spending categories and the total, as an index where 100 is the 2023 daily average.
- `age`: three age bands and the total, on the same index.
- `online`: the share of transactions made online, in per cent.

Raw columns: `series_group, series, spend_date, value`. One row per group, series and day that has a value.

Edition: the publication date in the file name.

Guards: each sheet must have a `Date` header, every filled cell must be a plain number, each sheet at least 2,000
days, and the newest day within 35 days of the publication date, so an old file under a new date stops the load.

Licence: Open Government Licence v3.0. Source: Revolut, via ONS.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import number
from loaders.sources import http

PAGE = "https://www.ons.gov.uk/economy/economicoutputandproductivity/output/datasets/revolutspendingondebitcards"
TABLE = "revolut_spending_values"
SCHEMA: Schema = [("series_group", "STRING"), ("series", "STRING"), ("spend_date", "DATE"), ("value", "FLOAT64")]
# Sheet names start with a table number that ONS may renumber, so sheets are found by the rest of the name.
SHEETS = {"category": "Spending by Sector NSA", "age": "Spending by Age NSA", "online": "Spending Online NSA"}
MINIMUM_DAYS = 2000
STALE_AFTER_DAYS = 35

_FILE = re.compile(r'href="(/file\?uri=[^"]*/revolutspendingondebitcards/\d{4}/revolutspendingondebitcardsdataset(\d{6})\.xlsx)"')
_PUBLISHED = re.compile(r"Date of publication:\s*(\d{1,2} [A-Z][a-z]+ \d{4})")
_NO_DATA = {"", "[x]", "[c]", "[z]"}


def _text(cell) -> str:
    return "" if cell is None else str(cell).strip()


def latest_file(html: str) -> tuple[str, str]:
    """(absolute URL, publication date `YYYY-MM-DD`) of the newest workbook linked from the landing page."""
    found = [(datetime.strptime(stamp, "%d%m%y").date(), path) for path, stamp in _FILE.findall(html)]
    if not found:
        raise ValueError("the landing page links no dataset file")
    published, path = max(found)
    return "https://www.ons.gov.uk" + path, published.isoformat()


def parse_sheet(rows: Iterable[tuple], group: str) -> list[list[str]]:
    """Long rows `[series_group, series, spend_date, value]` for one sheet."""
    rows = [tuple(row) for row in rows]
    header_at = next((i for i, row in enumerate(rows) if row and _text(row[0]) == "Date"), None)
    if header_at is None:
        raise ValueError(f"{group}: no 'Date' header row")
    series = {i: _text(name) for i, name in enumerate(rows[header_at]) if i > 0 and _text(name)}
    out = []
    for row in rows[header_at + 1:]:
        label = _text(row[0]) if row else ""
        if not label:
            continue
        day = datetime.strptime(label, "%d %b %Y").date().isoformat()
        for i, name in series.items():
            value = _text(row[i]) if i < len(row) else ""
            if value in _NO_DATA:
                continue
            if isinstance(row[i], float):
                value = f"{row[i]:.6f}".rstrip("0").rstrip(".")
            number(value, where=f"{group}, {label}, {name!r}")
            out.append([group, name, day, value])
    return out


def published_date(cover_rows: Iterable[tuple]) -> str:
    for row in cover_rows:
        for cell in row:
            match = _PUBLISHED.search(_text(cell))
            if match:
                return datetime.strptime(match.group(1), "%d %B %Y").date().isoformat()
    raise ValueError("the cover sheet has no publication date")


def check_newest_day(days: Iterable[str], published: str) -> None:
    newest = max(days)
    gap = (date.fromisoformat(published) - date.fromisoformat(newest)).days
    if gap > STALE_AFTER_DAYS:
        raise ValueError(f"newest day {newest} is {gap} days before the publication date {published}; the workbook looks out of date")


def _landing() -> str:
    response = requests.get(PAGE, headers=http.BROWSER_HEADERS, timeout=http.TIMEOUT)
    response.raise_for_status()
    return response.text


def edition() -> str:
    return latest_file(_landing())[1]


def load(client, workdir: Path) -> dict[str, int]:
    import openpyxl

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    url, _ = latest_file(_landing())
    book = openpyxl.load_workbook(http.download(url, workdir / "revolut.xlsx", headers=http.BROWSER_HEADERS), read_only=True, data_only=True)
    try:
        published = published_date(book["Cover"].iter_rows(values_only=True))
        rows = []
        for group, suffix in SHEETS.items():
            name = next((n for n in book.sheetnames if n.endswith(suffix)), None)
            if name is None:
                raise ValueError(f"the workbook has no sheet ending {suffix!r}")
            parsed = parse_sheet(book[name].iter_rows(values_only=True), group)
            days = {row[2] for row in parsed}
            if len(days) < MINIMUM_DAYS:
                raise ValueError(f"{group}: only {len(days)} days, expected at least {MINIMUM_DAYS}; the file looks truncated")
            check_newest_day(days, published)
            rows.extend(parsed)
    finally:
        book.close()
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
