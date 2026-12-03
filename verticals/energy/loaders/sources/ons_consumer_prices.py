"""Consumer price indices for all items, electricity and gas, monthly from 1988, from the ONS.

The Office for National Statistics publishes each consumer price index series as JSON at
`https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/<id>/mm23/data`. This loader keeps the CPI index
(2015 = 100) for all items (D7BT), electricity (D7DT) and gas (D7DU), so household energy prices can be set against
prices in general.

Raw columns: `series_id, series, month, index_2015`. One row per series and month.

Edition: the newest month across the series plus their release date.

Guards: each series must have its expected title, months must run without a gap from January 1988, and every value must
be a plain number.

Licence: Open Government Licence v3.0.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, check_unique, number
from loaders.sources.http import get_json

URL = "https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/{id}/mm23/data"
TABLE = "ons_consumer_prices"
SCHEMA: Schema = [("series_id", "STRING"), ("series", "STRING"), ("month", "DATE"), ("index_2015", "FLOAT64")]
# ONS id -> (our name, the start of ONS's title)
SERIES = {
    "D7BT": ("All items", "CPI INDEX 00: ALL ITEMS"),
    "D7DT": ("Electricity", "CPI INDEX 04.5.1 : ELECTRICITY"),
    "D7DU": ("Gas", "CPI INDEX 04.5.2 : GAS"),
}
MONTHS = {m: i for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), 1)}
FIRST_MONTH = (1988, 1)


def parse(series_id: str, payload: dict) -> list[list]:
    name, title = SERIES[series_id]
    published = payload["description"]["title"]
    if not published.startswith(title):
        raise ValueError(f"{series_id}: title is {published!r}, expected {title!r}...")
    rows = []
    for entry in payload["months"]:
        month = date(int(entry["year"]), MONTHS[entry["month"][:3].upper()], 1)
        rows.append([series_id, name, month.isoformat(), number(str(entry["value"]).strip(), where=f"{series_id} {month}")])
    numbers = [int(r[2][:4]) * 12 + int(r[2][5:7]) - 1 for r in rows]
    check_periods(numbers, noun="month", show=lambda n: f"{n // 12}-{n % 12 + 1:02d}",
                  first=FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1)
    return rows


def _fetch() -> tuple[list[list], str]:
    rows, releases = [], set()
    for series_id in SERIES:
        payload = get_json(URL.format(id=series_id.lower()), pause=1)
        releases.add(str(payload["description"].get("releaseDate", ""))[:10])
        rows += parse(series_id, payload)
    return rows, f"{max(r[2] for r in rows)[:7]} (released {max(releases)})"


def edition() -> str:
    return _fetch()[1]


def load(client, workdir: Path) -> dict[str, int]:
    rows, _ = _fetch()
    check_unique(rows, key=(0, 2), label="series, month")
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
