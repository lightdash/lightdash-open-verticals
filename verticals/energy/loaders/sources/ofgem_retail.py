"""Ofgem retail market indicators: every chart on the page, as one long table.

The page https://www.ofgem.gov.uk/retail-market-indicators lists each chart with a title and a chart id. The data behind a
chart is served by Ofgem's chart host at `https://app.everviz.com/inject/<id>/`, as a script holding the chart's CSV. The
ids can change when Ofgem republishes a chart, so charts are found by title on the page, never by a stored id.

Raw columns: `chart_key, chart_title, row_order, row_label, series_order, series, value`. One row per filled cell: the
row label is the first column of the chart's CSV (a quarter, a month, a supplier) and the series is the column heading.
Empty cells are left out. Labels and headings are kept as published; dbt turns them into dates and tidy names.

Edition: the page's "Retail highlights <month year>" heading plus a short hash of all the chart data, so a chart that
changes without a new heading still reloads.

Guards: every chart in `CHARTS` must be on the page and return data, every row of a chart must be as wide as its header,
and every filled cell must be a plain number.

Licence: Ofgem publishes its own material under the Open Government Licence v3.0. The page says some indicators reproduce
third-party data with permission, without naming which. Not confirmed chart by chart.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import number
from loaders.sources import http

PAGE = "https://www.ofgem.gov.uk/retail-market-indicators"
CHART_URL = "https://app.everviz.com/inject/{chart_id}/"
TABLE = "ofgem_chart_values"
SCHEMA: Schema = [("chart_key", "STRING"), ("chart_title", "STRING"), ("row_order", "INT64"), ("row_label", "STRING"),
                  ("series_order", "INT64"), ("series", "STRING"), ("value", "FLOAT64")]

# Our name for each chart -> the start of its title on the page (the tail of some titles carries a date range that moves).
CHARTS = {
    "active_suppliers": "Number of active domestic suppliers by fuel type",
    "electricity_market_share": "Electricity supply market shares by company: Domestic",
    "gas_market_share": "Gas supply market shares by company: Domestic",
    "entries_and_exits": "Supplier entries and exits in the domestic energy retail market",
    "bill_breakdown": "Large legacy suppliers: Domestic dual fuel bill breakdown over time",
    "retail_prices": "Retail price comparison by company and tariff type: Domestic",
    "cheapest_tariffs": "Cheapest tariffs by payment method: Typical domestic dual fuel customer",
    "supply_margins": "Pre-tax domestic supply margins of large legacy suppliers",
    "supplier_tariff_prices": "Average tariff prices by supplier: Standard variable and fixed default",
    "prepayment_prices": "Prepayment price cap and prices since January 2016",
    "price_cap_prepayment": "Costs included in price cap level: payment by prepayment",
    "price_cap_direct_debit": "Costs included in price cap level: payment by Direct Debit",
    "price_cap_standard_credit": "Costs included in price cap level: payment by standard credit",
    "electricity_accounts": "Number of domestic electricity customer accounts by supplier",
    "gas_accounts": "Number of domestic gas customer accounts by supplier",
    "switching": "Number of domestic customers switching supplier by fuel type",
    "switching_time": "Average switching time for domestic customers",
    "large_supplier_switching_rates": "Large suppliers: Internal and external switching rate by fuel type",
    "credit_balance_total": "Gross energy customer credit balance for live fixed Direct Debit",
    "credit_balance_per_household": "Average gross energy customer credit balance per household",
    "credit_balance_quartiles": "Quartiles of energy customer credit balances",
}

_CHART_DATA = re.compile(r"data-js-chart-modal-data='(\{.*?\})'>", re.S)
_CSV = re.compile(r'"csv":"((?:[^"\\]|\\.)*)"')
_HIGHLIGHTS = re.compile(r"Retail highlights\s+([A-Z][a-z]+ \d{4})")


def _get(url: str) -> str:
    response = http.get_with_retry(url, headers=http.BROWSER_HEADERS)
    return response.content.decode("utf-8", errors="replace")


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def find_charts(page: str) -> tuple[dict[str, tuple[str, str]], str]:
    """({our key: (chart id, title as published)}, the highlights month) from the page's HTML."""
    published = {}
    for match in _CHART_DATA.finditer(page):
        entry = json.loads(html.unescape(match.group(1)))
        published[_squash(entry["name"])] = entry["chart"]
    found = {}
    for key, start in CHARTS.items():
        titles = [title for title in published if title.startswith(start)]
        if len(titles) != 1:
            raise ValueError(f"{key}: expected one chart on the page titled {start!r}..., found {len(titles)}")
        found[key] = (published[titles[0]], titles[0])
    highlights = _HIGHLIGHTS.search(_squash(re.sub(r"<[^>]+>", " ", html.unescape(page))))
    if not highlights:
        raise ValueError("the page no longer has a 'Retail highlights <month year>' heading")
    return found, highlights.group(1)


def chart_csv(script: str, *, key: str) -> str:
    """The CSV text inside a chart host script."""
    match = _CSV.search(script)
    if not match:
        raise ValueError(f"{key}: the chart host's response holds no CSV")
    return json.loads('"' + match.group(1) + '"')


def read_chart(text: str, *, key: str, title: str) -> list[list]:
    """Long rows `[key, title, row_order, row_label, series_order, series, value]` for one chart's CSV."""
    first_line = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if ";" in first_line and "," not in first_line else ","
    table = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter) if row]
    if len(table) < 2:
        raise ValueError(f"{key}: the chart has no data rows")
    header = [_squash(cell) for cell in table[0]]
    rows = []
    for row_order, cells in enumerate(table[1:], start=1):
        if len(cells) != len(header):
            raise ValueError(f"{key}: row {row_order} has {len(cells)} cells, the header has {len(header)}")
        label = _squash(cells[0])
        if not label:
            raise ValueError(f"{key}: row {row_order} has no label")
        for series_order, (series, cell) in enumerate(zip(header[1:], cells[1:]), start=1):
            value = cell.replace(",", "").strip()
            if value == "":
                continue
            number(value, where=f"{key}, row {label!r}, column {series!r}")
            rows.append([key, title, row_order, label, series_order, series, value])
    if not rows:
        raise ValueError(f"{key}: the chart has no filled cells")
    return rows


def fetch_all() -> tuple[list[list], str]:
    """(every chart's long rows, the edition label)."""
    charts, highlights = find_charts(_get(PAGE))
    rows, digest = [], hashlib.sha256()
    for key, (chart_id, title) in charts.items():
        text = chart_csv(_get(CHART_URL.format(chart_id=chart_id)), key=key)
        digest.update(key.encode() + b"\0" + text.encode())
        rows.extend(read_chart(text, key=key, title=title))
    return rows, f"{highlights} ({digest.hexdigest()[:8]})"


def edition() -> str:
    return fetch_all()[1]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows, _ = fetch_all()
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
