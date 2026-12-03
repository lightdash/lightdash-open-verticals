"""ONS UK retail footfall, from BT Active Intelligence: weekly shop visits by region and by kind of place.

ONS publishes a new workbook most weeks as part of its real-time indicators, each in a folder named for its
publication date, and the dataset's landing page links them all. The loader takes the newest.

Two sheets are loaded, both weekly, not seasonally adjusted, as an index where 100 is the 2023 weekly average, from
July 2024. Weeks end on a Sunday. Local residents are not counted.

- `region`: the UK total, its four countries and the nine English regions.
- `site_type`: town and city centres, retail parks, and district or local centres.

Raw columns: `series_group, series, week_ending, value`. One row per group, series and week that has a value.

Edition: the publication date in the file name.

Guards: each sheet must have a `Week Ending` header, every week must end on a Sunday, every filled cell must be a
plain number, each sheet at least 100 weeks, and the newest week within 21 days of the publication date.

Licence: Open Government Licence v3.0. Source: BT Active Intelligence, via ONS.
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
from loaders.sources.ons_revolut_spending import published_date

PAGE = "https://www.ons.gov.uk/economy/economicoutputandproductivity/output/datasets/ukretailfootfall"
TABLE = "footfall_values"
SCHEMA: Schema = [("series_group", "STRING"), ("series", "STRING"), ("week_ending", "DATE"), ("value", "FLOAT64")]
# Sheet names start with a table number that ONS may renumber, so sheets are found by the rest of the name.
SHEETS = {"region": "Weekly by region", "site_type": "Weekly by site type"}
MINIMUM_WEEKS = 100
STALE_AFTER_DAYS = 21

_FILE = re.compile(r'href="(/file\?uri=[^"]*/ukretailfootfall/[^"/]+/ukretailfootfalldataset(\d{6})\.xlsx)"')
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


def _week(cell, group: str) -> str:
    day = cell.date() if isinstance(cell, datetime) else datetime.strptime(_text(cell)[:10], "%Y-%m-%d").date()
    if day.weekday() != 6:
        raise ValueError(f"{group}: week ending {day} is not a Sunday")
    return day.isoformat()


def parse_sheet(rows: Iterable[tuple], group: str) -> list[list[str]]:
    """Long rows `[series_group, series, week_ending, value]` for one sheet."""
    rows = [tuple(row) for row in rows]
    header_at = next((i for i, row in enumerate(rows) if row and _text(row[0]) == "Week Ending"), None)
    if header_at is None:
        raise ValueError(f"{group}: no 'Week Ending' header row")
    series = {i: _text(name) for i, name in enumerate(rows[header_at]) if i > 0 and _text(name)}
    out = []
    for row in rows[header_at + 1:]:
        if not row or row[0] is None or not _text(row[0]):
            continue
        week = _week(row[0], group)
        for i, name in series.items():
            value = _text(row[i]) if i < len(row) else ""
            if value in _NO_DATA:
                continue
            if isinstance(row[i], float):
                value = f"{row[i]:.6f}".rstrip("0").rstrip(".")
            number(value, where=f"{group}, {week}, {name!r}")
            out.append([group, name, week, value])
    return out


def check_newest_week(weeks: Iterable[str], published: str) -> None:
    newest = max(weeks)
    gap = (date.fromisoformat(published) - date.fromisoformat(newest)).days
    if gap > STALE_AFTER_DAYS:
        raise ValueError(f"newest week {newest} is {gap} days before the publication date {published}; the workbook looks out of date")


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
    book = openpyxl.load_workbook(http.download(url, workdir / "footfall.xlsx", headers=http.BROWSER_HEADERS), read_only=True, data_only=True)
    try:
        published = published_date(book["Cover"].iter_rows(values_only=True))
        rows = []
        for group, suffix in SHEETS.items():
            name = next((n for n in book.sheetnames if n.endswith(suffix)), None)
            if name is None:
                raise ValueError(f"the workbook has no sheet ending {suffix!r}")
            parsed = parse_sheet(book[name].iter_rows(values_only=True), group)
            weeks = {row[2] for row in parsed}
            if len(weeks) < MINIMUM_WEEKS:
                raise ValueError(f"{group}: only {len(weeks)} weeks, expected at least {MINIMUM_WEEKS}; the file looks truncated")
            check_newest_week(weeks, published)
            rows.extend(parsed)
    finally:
        book.close()
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
