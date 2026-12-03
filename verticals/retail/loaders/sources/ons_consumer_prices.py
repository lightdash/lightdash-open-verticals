"""ONS consumer price inflation: four CPI indices, monthly, from the ONS time series API.

Each series is fetched on its own from `/timeseries/<cdid>/mm23/data`, which ONS serves as JSON, with three seconds
between calls as ONS asks.

Raw columns: `cdid, series, month_start, value`. The index is 2015 = 100.

Edition: the newest month of the all-items index, as ONS labels it, such as `2026 OCT`.

Guards: every series must be present, each title must still name what the series is (ONS reuses nothing, but a
title check stops a wrong id loading silently), every value must be a plain number, and each series must reach the
same newest month.

Licence: Open Government Licence v3.0.
"""

from __future__ import annotations

import csv
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import number
from loaders.sources import http

URL = "https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/{cdid}/mm23/data"
TABLE = "cpi_values"
SCHEMA: Schema = [("cdid", "STRING"), ("series", "STRING"), ("month_start", "DATE"), ("value", "FLOAT64")]
# cdid: (our name, text the ONS title must start with)
SERIES = {
    "D7BT": ("All items", "CPI INDEX 00: ALL ITEMS"),
    "D7BU": ("Food and soft drinks", "CPI INDEX 01 : FOOD AND NON-ALCOHOLIC BEVERAGES"),
    "D7BW": ("Clothing and footwear", "CPI INDEX 03 : CLOTHING AND FOOTWEAR"),
    "D7BY": ("Furniture and household goods", "CPI INDEX 05 : FURN, HH EQUIP"),
}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def parse_series(cdid: str, body: dict) -> list[list[str]]:
    """Rows `[cdid, series, month_start, value]` for one series' JSON."""
    name, title = SERIES[cdid]
    published = body.get("description", {}).get("title", "")
    if not published.startswith(title):
        raise ValueError(f"{cdid}: the title is now {published!r}, expected it to start {title!r}")
    rows = []
    for month in body.get("months", []):
        value = str(month.get("value", "")).strip()
        if not value:
            continue
        number(value, where=f"{cdid}, {month.get('date')}")
        year, label = month["date"].split()
        rows.append([cdid, name, f"{int(year):04d}-{MONTHS.index(label) + 1:02d}-01", value])
    return rows


def _fetch(cdid: str, pause: float) -> dict:
    return http.get_json(URL.format(cdid=cdid.lower()), pause=pause)


def edition() -> str:
    return _fetch("D7BT", 0)["months"][-1]["date"]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows, newest = [], {}
    for i, cdid in enumerate(SERIES):
        parsed = parse_series(cdid, _fetch(cdid, 3.0 if i else 0))
        if not parsed:
            raise ValueError(f"{cdid}: no monthly values")
        newest[cdid] = max(r[2] for r in parsed)
        rows.extend(parsed)
    if len(set(newest.values())) != 1:
        raise ValueError(f"the series end in different months: {newest}")
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
