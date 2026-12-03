"""Ofgem wholesale market indicators: the wholesale gas and electricity price charts, as one long table.

The page https://www.ofgem.gov.uk/wholesale-market-indicators is built the same way as the retail page: each chart has a
title and an id on Ofgem's chart host, so this loader reuses the retail loader's chart reading and finds each chart by
the start of its title.

Raw columns: `chart_key, chart_title, row_order, row_label, series_order, series, value`, as for `ofgem_chart_values`.
Dates are kept as published: the monthly charts write them month first (`09/01/2026`), the weekly and spread charts day
first (`14/09/2026`), so dbt parses each chart with its own format.

Edition: a short hash of all the chart data, so any change reloads.

Guards: every chart in `CHARTS` must be on the page and return data, rows must be as wide as their header and every
filled cell a plain number (the retail loader's checks).

Licence: Open Government Licence v3.0 for Ofgem's own material. The wholesale prices are assessed by price reporting
agencies, which Ofgem credits on the page.
"""

from __future__ import annotations

import csv
import hashlib
import html
import json
from pathlib import Path

from loaders.bq import replace_table
from loaders.sources import ofgem_retail as retail

PAGE = "https://www.ofgem.gov.uk/wholesale-market-indicators"
TABLE = "ofgem_wholesale_chart_values"
SCHEMA = retail.SCHEMA

# Our name for each chart -> the start of its title on the page.
CHARTS = {
    "electricity_day_ahead_monthly": "Electricity prices: day-ahead baseload contracts - monthly average",
    "gas_day_ahead_monthly": "Gas prices: day-ahead contracts",
    "electricity_forward_weekly": "Electricity prices: forward delivery contracts - weekly average",
    "gas_forward_weekly": "Gas prices: forward delivery contracts - weekly average",
    "spark_dark_spreads": "Spark and dark spreads",
}


def find_charts(page: str) -> dict[str, tuple[str, str]]:
    """{our key: (chart id, title as published)}."""
    published = {}
    for match in retail._CHART_DATA.finditer(page):
        entry = json.loads(html.unescape(match.group(1)))
        published[retail._squash(entry["name"])] = entry["chart"]
    found = {}
    for key, start in CHARTS.items():
        titles = [title for title in published if title.startswith(start)]
        if len(titles) != 1:
            raise ValueError(f"{key}: expected one chart on the page titled {start!r}..., found {len(titles)}")
        found[key] = (published[titles[0]], titles[0])
    return found


def fetch_all() -> tuple[list[list], str]:
    rows, digest = [], hashlib.sha256()
    for key, (chart_id, title) in find_charts(retail._get(PAGE)).items():
        text = retail.chart_csv(retail._get(retail.CHART_URL.format(chart_id=chart_id)), key=key)
        digest.update(key.encode() + b"\0" + text.encode())
        rows.extend(retail.read_chart(text, key=key, title=title))
    return rows, digest.hexdigest()[:12]


def edition() -> str:
    return fetch_all()[1]


def load(client, workdir: Path) -> dict[str, int]:
    rows, _ = fetch_all()
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
