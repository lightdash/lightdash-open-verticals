"""Welsh Government new house building: new dwellings started and completed, by council and quarter, from StatsWales.

Two StatsWales datasets, each downloaded whole as CSV from the StatsWales API (`api.stats.gov.wales/v1/<id>/download/
csv`, no key):

- "New dwellings started by local authority, tenure and dwelling type" (`STARTS`), header `Data values, Data
  description, Period, Area, Dwelling type, Notes`;
- "New dwellings completed by local authority, tenure, dwelling type and number of bedrooms" (`COMPLETIONS`), the same
  with `Number of bedrooms` before `Notes`.

`Data description` names the tenure and the stage together ("Total new dwellings started", "Private enterprise new
dwellings completed" and so on: total, private enterprise, registered social landlords, local authority). `Period` is a
financial-year quarter (`Q1 2026-27` is April to June 2026; Q4 is January to March of the second year) or a whole
financial year (`2025-26`). `Area` is Wales, three regions or one of the 22 councils, by name only.

Only quarters are loaded, only the dwelling type `Total` and, for completions, `Number of bedrooms` `Total`. Regions and
whole years are dropped. Councils are coded from their names (`COUNCILS`, today's 22 principal areas, unchanged since
1996).

Raw columns: `area_code, area_name, area_level, quarter_start, sector, stage, dwellings`, one row per area, calendar
quarter, sector and stage. `area_level` is `local_authority` or `country`; `quarter_start` is the first day of the
calendar quarter; `sector` is `all`, `private`, `registered_social_landlord` or `local_authority`; `stage` is `starts` or
`completions`.

Coverage: Wales from 1974; the councils from April 1996. The publisher has no quarters for the financial years 2020-21
and 2021-22 (collection was suspended in the pandemic and only yearly totals were gathered), so April 2020 to March 2022
is missing for every area; that gap is expected (`MISSING`) and any other gap fails the load.

Edition: the published revision's `publish_at` date of the two datasets, newest first.

Guards: the header, every description, area and dwelling type known, whole numbers, no repeated key, the 22 councils in
every quarter from April 1996, no gap but the expected one, and the councils adding up to Wales for every quarter,
sector and stage.

Licence: Open Government Licence v3.0 (the StatsWales default for Welsh Government statistics). Attribution: Welsh
Government, StatsWales.
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import http

API = "https://api.stats.gov.wales/v1/{id}"
STARTS = "9b6ebb74-1e7f-43e3-9835-89cac8fec942"
COMPLETIONS = "60138097-1bda-4bde-8631-28b5f6a97764"
TABLE = "wales_new_dwellings"
COLUMNS = ["area_code", "area_name", "area_level", "quarter_start", "sector", "stage", "dwellings"]
SCHEMA = [(c, "DATE" if c == "quarter_start" else "INT64" if c == "dwellings" else "STRING") for c in COLUMNS]
HEADERS = {
    STARTS: ["Data values", "Data description", "Period", "Area", "Dwelling type", "Notes"],
    COMPLETIONS: ["Data values", "Data description", "Period", "Area", "Dwelling type", "Number of bedrooms", "Notes"],
}
STAGES = {STARTS: "starts", COMPLETIONS: "completions"}
VERBS = {STARTS: "started", COMPLETIONS: "completed"}
SECTORS = {
    "Total": "all",
    "Private enterprise": "private",
    "Registered social landlords": "registered_social_landlord",
    "Local authority": "local_authority",
}
COUNCILS = {
    "Isle of Anglesey": "W06000001", "Gwynedd": "W06000002", "Conwy": "W06000003", "Denbighshire": "W06000004",
    "Flintshire": "W06000005", "Wrexham": "W06000006", "Ceredigion": "W06000008", "Pembrokeshire": "W06000009",
    "Carmarthenshire": "W06000010", "Swansea": "W06000011", "Neath Port Talbot": "W06000012", "Bridgend": "W06000013",
    "Vale of Glamorgan": "W06000014", "Cardiff": "W06000015", "Rhondda Cynon Taf": "W06000016",
    "Caerphilly": "W06000018", "Blaenau Gwent": "W06000019", "Torfaen": "W06000020", "Monmouthshire": "W06000021",
    "Newport": "W06000022", "Powys": "W06000023", "Merthyr Tydfil": "W06000024",
}
WALES = ("W92000004", "Wales")
REGIONS = {"North Wales", "Mid and South West Wales", "South East Wales"}
DWELLING_TYPES = {"Total", "Houses", "Flats"}
FIRST_COUNCIL_QUARTER = date(1996, 4, 1)
# April 2020 to March 2022: the financial years 2020-21 and 2021-22, published only as yearly totals
MISSING = frozenset(date(y, m, 1) for y, m in [(2020, 4), (2020, 7), (2020, 10), (2021, 1), (2021, 4), (2021, 7),
                                               (2021, 10), (2022, 1)])
PERIOD = re.compile(r"Q([1-4]) (\d{4})-(\d{2})")
DESCRIPTION = re.compile(r"(.+) new dwellings (started|completed)")


def quarter_start(period: str) -> date | None:
    """`Q1 2026-27` is 1 April 2026, `Q4 2026-27` is 1 January 2027; a whole year such as `2025-26` is None."""
    match = PERIOD.fullmatch(period.strip())
    if not match:
        if re.fullmatch(r"\d{4}-\d{2}", period.strip()):
            return None
        raise ValueError(f"{period!r} is not a financial year or a quarter of one")
    quarter, year, _ = match.groups()
    month = 3 * int(quarter) + 1
    return date(int(year) + (month > 12), (month - 1) % 12 + 1, 1)


def _next_quarter(day: date) -> date:
    months = day.year * 12 + day.month - 1 + 3
    return date(months // 12, months % 12 + 1, 1)


def parse(text: str, dataset: str) -> list[list]:
    where = f"StatsWales {STAGES[dataset]}"
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = next(reader, [])
    checks.check_header(header, HEADERS[dataset], where=where)
    out = []
    for raw in reader:
        if not raw:
            continue
        row = dict(zip(header, raw))
        if row["Dwelling type"] not in DWELLING_TYPES:
            raise ValueError(f"{where}: unknown dwelling type {row['Dwelling type']!r}")
        if row["Dwelling type"] != "Total" or row.get("Number of bedrooms", "Total") != "Total":
            continue
        start = quarter_start(row["Period"])
        if start is None:
            continue
        match = DESCRIPTION.fullmatch(row["Data description"].strip())
        if not match or match.group(1) not in SECTORS or match.group(2) != VERBS[dataset]:
            raise ValueError(f"{where}: unknown description {row['Data description']!r}")
        area = row["Area"].strip()
        if area in REGIONS:
            continue
        if area == WALES[1]:
            code, level = WALES[0], "country"
        elif area in COUNCILS:
            code, level = COUNCILS[area], "local_authority"
        else:
            raise ValueError(f"{where}: unknown area {area!r}")
        value = row["Data values"].strip()
        if not re.fullmatch(r"\d+", value):
            raise ValueError(f"{where} {row['Period']} {area}: {value!r} is not a whole number")
        out.append([code, area, level, start.isoformat(), SECTORS[match.group(1)], STAGES[dataset], int(value)])
    return out


def check(rows: list[list]) -> None:
    checks.check_unique(rows, key=(0, 3, 4, 5), label="area, quarter, sector, stage")
    councils: dict[tuple, set] = defaultdict(set)
    sums: dict[tuple, int] = defaultdict(int)
    wales: dict[tuple, int] = {}
    for code, _, level, start, sector, stage, value in rows:
        key = (start, sector, stage)
        if level == "country":
            wales[key] = value
        else:
            councils[key].add(code)
            sums[key] += value
    for key, codes in sorted(councils.items()):
        if len(codes) != len(COUNCILS):
            raise ValueError(f"{key[0]} {key[2]}: {len(codes)} councils, expected {len(COUNCILS)}")
        if key in wales and sums[key] != wales[key]:
            raise ValueError(f"{key[0]} {key[1]} {key[2]}: councils add up to {sums[key]:,}, Wales is {wales[key]:,}")
    for stage in STAGES.values():
        quarters = {date.fromisoformat(k[0]) for k in councils if k[2] == stage}
        if not quarters:
            raise ValueError(f"no council figures for {stage}")
        expected, at = set(), FIRST_COUNCIL_QUARTER
        while at <= max(quarters):
            if at not in MISSING:
                expected.add(at)
            at = _next_quarter(at)
        if quarters != expected:
            gaps = sorted(expected - quarters)
            extra = sorted(quarters - expected)
            raise ValueError(f"{stage}: quarters missing {gaps[:4]} or unexpected {extra[:4]}")


def _revision_date(dataset: str) -> str:
    info = http.get_json(API.format(id=dataset))
    published = [r["publish_at"] for r in info.get("revisions", []) if r.get("approved_at")]
    if not published:
        raise ValueError(f"StatsWales dataset {dataset} has no published revision")
    return max(published)[:10]


def edition() -> str:
    return max(_revision_date(d) for d in STAGES)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for dataset, stage in STAGES.items():
        file = http.download(API.format(id=dataset) + "/download/csv", workdir / f"wales_{stage}.csv")
        rows += parse(file.read_text(encoding="utf-8-sig"), dataset)
    check(rows)
    target = write_csv([COLUMNS, *rows], workdir / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
