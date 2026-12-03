"""UK bank holidays from gov.uk, for England and Wales, Scotland and Northern Ireland.

gov.uk serves one JSON file with a list of holidays per division. It keeps only a few past years (from 2021 at the
time of writing) and the next few to come, so days before the first listed holiday are not known to be ordinary days.

Raw columns: `division, holiday_date, holiday, notes`. Notes say when a day is a substitute for one on a weekend.

Edition: the newest holiday listed, which changes when gov.uk adds a year.

Guards: all three divisions must be present, each with at least 30 holidays.

Licence: Open Government Licence v3.0.
"""

from __future__ import annotations

import csv
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.sources import http

URL = "https://www.gov.uk/bank-holidays.json"
TABLE = "bank_holidays"
SCHEMA: Schema = [("division", "STRING"), ("holiday_date", "DATE"), ("holiday", "STRING"), ("notes", "STRING")]
DIVISIONS = {"england-and-wales": "England and Wales", "scotland": "Scotland", "northern-ireland": "Northern Ireland"}
MINIMUM_PER_DIVISION = 30


def parse(body: dict, *, minimum_per_division: int = MINIMUM_PER_DIVISION) -> list[list[str]]:
    rows = []
    for key, name in DIVISIONS.items():
        if key not in body:
            raise ValueError(f"the file has no {key} division")
        events = body[key].get("events", [])
        if len(events) < minimum_per_division:
            raise ValueError(f"{key}: only {len(events)} holidays, expected at least {minimum_per_division}")
        rows += [[name, e["date"], e["title"], e.get("notes", "")] for e in events]
    return rows


def edition() -> str:
    body = http.get_json(URL)
    return max(e["date"] for d in DIVISIONS for e in body.get(d, {}).get("events", []))


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows = parse(http.get_json(URL))
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
