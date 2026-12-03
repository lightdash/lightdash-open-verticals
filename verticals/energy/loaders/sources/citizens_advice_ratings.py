"""Citizens Advice energy supplier ratings, quarterly from Q4 2017.

Citizens Advice rates every domestic energy supplier with more than 25,000 customers each quarter, from one to five
stars (the method before Q3 2020 could score below one: Iresa had 0.35 in Q1 2018), on complaints, ease of contact, billing and metering, and (until Q3 2025) guarantees and switching. Its "Historic
star rating data" page (https://www.citizensadvice.org.uk/policy/publications/historic-star-rating-data/) links each
chart's data as a published Google Sheet. This loader reads four of them:

- `star_rating`: the overall star rating (up to 5), Chart 1, every supplier rated since Q4 2017, including those that
  have since failed or been bought.
- `contact_ease_rating`: the contact ease rating (1 to 5) from call waits, emails and, from Q4 2025, other channels,
  Chart 4, current suppliers from Q3 2020.
- `call_wait_seconds`: the average call wait in seconds, Chart 5, current suppliers from Q4 2017.
- `complaints_per_10000`: the weighted complaints score per 10,000 customers, from the Energy Ombudsman, the Citizens
  Advice consumer service and the Extra Help Unit, Chart 12, current suppliers from Q4 2018.

The links are found on the page by chart title, so a new quarter's sheet is picked up without a code change. The
median and average rows and columns Citizens Advice adds are left out: they can be recomputed. Citizens Advice changed
the method in Q3 2020 and again in Q4 2025 and warns against comparing overall ratings across methods.

Raw columns: `measure, supplier_published, quarter, quarter_start, value`. One row per measure, supplier and quarter
with a figure. `supplier_published` is the name as Citizens Advice writes it in that sheet (the sheets differ, such as
`ScottishPower` and `Scottish Power`); the models map it to the supplier names used for market share.

Edition: the newest quarter across the four sheets.

Guards: each of the four charts must be linked from the page, each sheet must have at least `MINIMUM_SUPPLIERS`
suppliers, ratings must lie between 0 and 5 (contact ease between 1 and 5) and waits and complaints must not be negative, every quarter label must
parse and no supplier may appear twice in a quarter.

Licence: not an open licence. The Citizens Advice website terms
(https://www.citizensadvice.org.uk/about-us/information/terms-and-conditions/) reserve copyright and forbid copying for
a commercial purpose without written permission. Josh Elston-Green decided on 2026-12-03 to include the ratings in this
showcase, credited to Citizens Advice on every chart and on "About the data".
"""

from __future__ import annotations

import csv
import html
import io
import re
from datetime import date
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number
from loaders.sources.http import BROWSER_HEADERS, TIMEOUT

PAGE = "https://www.citizensadvice.org.uk/policy/publications/historic-star-rating-data/"
TABLE = "citizens_advice_ratings"
SCHEMA: Schema = [
    ("measure", "STRING"), ("supplier_published", "STRING"), ("quarter", "STRING"), ("quarter_start", "DATE"),
    ("value", "FLOAT64"),
]
# measure: (start of the chart's title on the page, lowest allowed value, highest allowed value)
CHARTS = {
    "star_rating": ("Chart 1: Star Rating Timeline", 0, 5),
    "contact_ease_rating": ("Chart 4: Contact Ease Rating", 1, 5),
    "call_wait_seconds": ("Chart 5: Average Call Wait Time", 0, None),
    "complaints_per_10000": ("Chart 12: Complaints Ratio", 0, None),
}
SUMMARIES = {"median", "average"}
MINIMUM_SUPPLIERS = 10
QUARTER = re.compile(r"Q([1-4]) (\d{4})")
LINK = re.compile(r'href="(https://docs\.google\.com/spreadsheets/d/e/[^"/]+)/pubhtml[^"]*"[^>]*>([^<]*)')


def quarter_start(label: str) -> date:
    """`'Q4 2017'` becomes 2017-10-01."""
    match = QUARTER.fullmatch(label.strip())
    if not match:
        raise ValueError(f"{label!r} is not a quarter like 'Q4 2017'")
    return date(int(match.group(2)), 3 * int(match.group(1)) - 2, 1)


def find_links(page: str) -> dict[str, str]:
    """The CSV address of each chart's published sheet, found by the link text naming the chart."""
    links = {}
    for base, text in LINK.findall(page):
        text = html.unescape(text)
        for measure, (title, _, _) in CHARTS.items():
            if title in text and measure not in links:
                links[measure] = f"{base}/pub?output=csv"
    missing = [CHARTS[m][0] for m in CHARTS if m not in links]
    if missing:
        raise ValueError(f"no link on the page for: {missing}")
    return links


def parse(measure: str, text: str) -> list[list]:
    """Raw rows from one sheet. Chart 1 has a row per supplier and a column per quarter; the others the reverse."""
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    header = [h.strip() for h in rows[0]]
    by_supplier = bool(QUARTER.fullmatch(header[1]))
    _, low, high = CHARTS[measure]
    out = []
    for row in rows[1:]:
        first = row[0].strip()
        if first.lower() in SUMMARIES:
            continue
        for column, cell in zip(header[1:], row[1:]):
            cell = cell.strip()
            if not column or column.lower() in SUMMARIES or cell in ("", "-"):
                continue
            supplier, quarter = (first, column) if by_supplier else (column, first)
            where = f"{measure}, {supplier}, {quarter}"
            value = number(cell, where=where)
            if float(value) < low or (high is not None and float(value) > high):
                raise ValueError(f"{where}: {value} is outside {low} to {high}")
            out.append([measure, supplier, quarter, quarter_start(quarter).isoformat(), value])
    suppliers = {r[1] for r in out}
    if len(suppliers) < MINIMUM_SUPPLIERS:
        raise ValueError(f"{measure}: only {len(suppliers)} suppliers, expected at least {MINIMUM_SUPPLIERS}")
    return out


def _get(url: str) -> str:
    response = requests.get(url, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.content.decode("utf-8-sig")


def _rows() -> list[list]:
    rows = []
    for measure, url in find_links(_get(PAGE)).items():
        rows += parse(measure, _get(url))
    return rows


def edition() -> str:
    newest = max(date.fromisoformat(r[3]) for r in _rows())
    return f"Q{(newest.month - 1) // 3 + 1} {newest.year}"


def load(client, workdir: Path) -> dict[str, int]:
    rows = _rows()
    check_unique(rows, key=(0, 1, 2), label="measure, supplier, quarter")
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
