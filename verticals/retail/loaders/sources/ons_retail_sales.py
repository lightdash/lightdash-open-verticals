"""ONS Retail Sales Index time series (dataset DRSI): every series, monthly, as one long table.

The file is one wide CSV. The first rows describe each series (`Title`, `CDID`, `PreUnit`, `Unit`, `Release Date`,
`Next release`, `Important Notes`); the rest are periods labelled `1988`, `1988 Q1` or `1988 JAN`. Only the monthly
rows are loaded, one row per series and month that has a value.

Raw columns: `cdid, title, unit, month_label, month_start, value`. The unit is ONS's pre-unit and unit joined, so
"£" and "m" become "£m". Series are identified by their CDID, a four character id that ONS keeps stable; titles get
reworded between releases, so nothing downstream should match on a title.

Edition: the file's release date.

Guards: every series in `REQUIRED_CDIDS` must be present, every filled cell must be a plain number, and the newest
month must be within two months of the release date, so an old file under a new date stops the load.

Licence: Open Government Licence v3.0.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods, number
from loaders.sources import http

URL = "https://www.ons.gov.uk/file?uri=/businessindustryandtrade/retailindustry/datasets/retailsales/current/drsi.csv"
TABLE = "ons_series_values"
SCHEMA: Schema = [("cdid", "STRING"), ("title", "STRING"), ("unit", "STRING"), ("month_label", "STRING"),
                  ("month_start", "DATE"), ("value", "FLOAT64")]

# The series the models read. A release without one of these fails the load.
REQUIRED_CDIDS = {
    "J4MC": "Online sales as a share of all retailing",
    "JE2J": "Online sales, average week, all retailing",
    "JE4W": "Average weekly value, all retailing",
    "J43S": "All retailers excluding fuel, value index, not seasonally adjusted",
    "EAFS": "Food stores, value index",
    "EAFU": "Clothing and footwear stores, value index",
    "EAFV": "Household goods stores, value index",
    "EAFW": "Other non-food stores, value index",
    "EAGE": "Non-specialised non-food stores (department stores), value index",
    "KQ77": "Online share, food stores",
    "KQ7B": "Online share, clothing and footwear stores",
    "KQ7C": "Online share, household goods stores",
    "KQ79": "Online share, other non-food stores",
    "KQ7A": "Online share, non-store retailing",
    "KQ76": "Online share, non-specialised stores",
    "KQ7F": "Online sales, average week, food stores",
    "KQ7E": "Online sales, average week, non-specialised stores",
    "KQ7J": "Online sales, average week, clothing and footwear stores",
    "KQ7K": "Online sales, average week, household goods stores",
    "KQ7H": "Online sales, average week, other non-food stores",
    "KQ7I": "Online sales, average week, non-store retailing",
}

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_MONTH_LABEL = re.compile(r"(\d{4}) ([A-Z]{3})")
STALE_AFTER_MONTHS = 2


def _month_number(year: int, month: int) -> int:
    return year * 12 + month - 1


def _show(number_: int) -> str:
    return f"{MONTHS[number_ % 12]} {number_ // 12}"


def parse(text: str) -> tuple[list[list[str]], dict]:
    """(long rows `[cdid, title, unit, month_label, month_start, value]`, the release dates) from the file's text."""
    table = [row for row in csv.reader(io.StringIO(text.lstrip("﻿"))) if row]
    described = {row[0]: row for row in table if row[0] and not row[0][0].isdigit()}
    for label in ("Title", "CDID", "Unit", "Release Date"):
        if label not in described:
            raise ValueError(f"the file has no {label!r} row")
    titles, cdids = described["Title"], described["CDID"]
    pre_units = described.get("PreUnit", [""] * len(cdids))
    units = described["Unit"]
    missing = sorted(set(REQUIRED_CDIDS) - set(cdids[1:]))
    if missing:
        raise ValueError(f"the file no longer holds series {', '.join(missing)}")

    released = datetime.strptime(described["Release Date"][1], "%d-%m-%Y").date()
    next_release = described.get("Next release", ["", ""])[1]

    rows, months = [], set()
    for row in table:
        match = _MONTH_LABEL.fullmatch(row[0])
        if not match or match.group(2) not in MONTHS:
            continue
        year, month = int(match.group(1)), MONTHS.index(match.group(2)) + 1
        start = f"{year:04d}-{month:02d}-01"
        for i in range(1, len(cdids)):
            value = row[i].strip() if i < len(row) else ""
            if value == "":
                continue
            number(value, where=f"series {cdids[i]}, {row[0]}")
            rows.append([cdids[i], titles[i], pre_units[i] + units[i], row[0], start, value])
            months.add(_month_number(year, month))
    if not rows:
        raise ValueError("the file has no monthly values")
    floor = _month_number(released.year, released.month) - STALE_AFTER_MONTHS
    if max(months) < floor:
        check_periods([max(months)], noun="month", show=_show, newest_floor=floor,
                      release=released.isoformat(), tolerance=f"{STALE_AFTER_MONTHS} months")
    return rows, {"release_date": released.isoformat(), "next_release": next_release}


def fetch() -> str:
    response = requests.get(URL, headers=http.BROWSER_HEADERS, timeout=http.TIMEOUT)
    response.raise_for_status()
    return response.content.decode("utf-8-sig")


def edition() -> str:
    return parse(fetch())[1]["release_date"]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows, _ = parse(fetch())
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
