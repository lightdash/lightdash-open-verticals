"""Jobs, average hourly pay and producer prices for the four consulting industries, from the US Bureau of Labor Statistics.

Series (all not seasonally adjusted, so they sit beside the unadjusted Census figures):
- Current Employment Statistics: all employees in thousands (`CEU60<naics>01`) and average hourly earnings of all
  employees in dollars (`CEU60<naics>03`), for 54 (all professional, scientific and technical services) and the four
  industries.
- Producer price index by industry (`PCU...`), December 2006 = 100 or as the BLS sets it per series. BLS publishes no
  index for 5415, so prices cover 5412 (CPA firms), 5413 (engineering services) and 5416 (management consulting).

Raw columns: `series_id, naics, measure, month, value, is_preliminary`. One row per series and month.

The keyless v1 API allows 25 series and ten years per query and 25 queries a day per address; a load makes three
queries (2006 to now). If BLS_API_KEY is set (or ~/.config/lightdash-showcases/keys/BLS_API_KEY exists) the v2 API is
used instead, with higher limits.

Edition: the newest month any series has, plus whether it is still preliminary, so the revision that drops the
preliminary flag also reloads.

Licence: BLS data is in the public domain. Source: US Bureau of Labor Statistics.
"""

from __future__ import annotations

import csv
import datetime as dt
import os
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique

TABLE = "bls_industry"
SCHEMA: Schema = [("series_id", "STRING"), ("naics", "STRING"), ("measure", "STRING"), ("month", "DATE"),
                  ("value", "FLOAT64"), ("is_preliminary", "BOOL")]
FIRST_YEAR = 2006  # average hourly earnings start in March 2006
SPAN = 10  # years per query
INDUSTRIES = ("54", "5412", "5413", "5415", "5416")
SERIES = {
    **{f"CEU60{n}{'0' * (6 - len(n))}01": (n, "employees_thousands") for n in INDUSTRIES},
    **{f"CEU60{n}{'0' * (6 - len(n))}03": (n, "average_hourly_earnings") for n in INDUSTRIES},
    "PCU541211541211": ("5412", "producer_price_index"),
    "PCU541330541330": ("5413", "producer_price_index"),
    "PCU541610541610": ("5416", "producer_price_index"),
}
TIMEOUT = 120


def _key() -> str | None:
    key = os.environ.get("BLS_API_KEY")
    path = Path.home() / ".config" / "lightdash-showcases" / "keys" / "BLS_API_KEY"
    if not key and path.exists():
        key = path.read_text().strip()
    return key or None


def _query(start: int, end: int) -> dict:
    key = _key()
    url = f"https://api.bls.gov/publicAPI/{'v2' if key else 'v1'}/timeseries/data/"
    body = {"seriesid": list(SERIES), "startyear": str(start), "endyear": str(end)}
    if key:
        body["registrationkey"] = key
    response = requests.post(url, json=body, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS refused the query: {payload.get('status')} {payload.get('message')}")
    return payload


def parse(payload: dict) -> list[list]:
    """Monthly rows (M01 to M12; the annual average M13 is dropped)."""
    out = []
    for series in payload["Results"]["series"]:
        naics, measure = SERIES[series["seriesID"]]
        for point in series["data"]:
            period = point["period"]
            if not period.startswith("M") or period == "M13" or point["value"] in ("-", ""):
                continue
            preliminary = any(f.get("code") == "P" for f in point.get("footnotes", []) if f)
            out.append([series["seriesID"], naics, measure, f"{point['year']}-{period[1:]}-01",
                        float(point["value"]), preliminary])
    return out


def check_series(rows: list[list]) -> None:
    found = {r[0] for r in rows}
    missing = sorted(set(SERIES) - found)
    if missing:
        raise ValueError(f"BLS returned no data for: {', '.join(missing)}")
    for series_id in SERIES:
        months = sorted({r[3] for r in rows if r[0] == series_id})
        if len(months) < 12 * 15:
            raise ValueError(f"{series_id}: only {len(months)} months, expected at least 180; the load looks short")


def _rows(first: int = FIRST_YEAR) -> list[list]:
    this_year = dt.date.today().year
    rows = []
    for start in range(first, this_year + 1, SPAN):
        rows += parse(_query(start, min(start + SPAN - 1, this_year)))
    return rows


def edition() -> str:
    year = dt.date.today().year
    rows = parse(_query(year - 1, year))
    newest = max(r[3] for r in rows)
    preliminary = sum(1 for r in rows if r[3] == newest and r[5])
    return f"{newest[:7]} ({preliminary} preliminary)"


def load(client, workdir: Path) -> dict[str, int]:
    rows = _rows()
    check_series(rows)
    check_unique(rows, key=(0, 3), label="series, month")
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
