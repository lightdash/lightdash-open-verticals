"""Scottish Government new build housing starts and completions, by council area and quarter, from data.gov.scot.

The dataset "New Build Housing Starts and Completions" (data.gov.scot, slug `new_build_housing_starts_and_completions`)
counts new homes started and finished each quarter, by housing sector, from councils' quarterly returns (private and
council building) and the Scottish Government's own records (housing associations). One long CSV with the columns
`GeographyCode, GeographyName, GeographyType, DateCode, Measurement, Units, Value, Housing Sector, Build Type`, for
health boards, the 32 council areas (`S12`) and Scotland (`S92000003`), quarters `1996-Q3` onwards.

`Housing Sector` is `All`, `Private`, `Local Authority` or `Housing Association`; `Build Type` is `Starts`,
`Completions` or `Approvals` (housing associations only). The publisher's `All` starts add private and council starts to
housing association approvals, not their starts, because approvals are the better-recorded measure for associations.

Only council areas and Scotland are loaded.

Raw columns: `area_code, area_name, area_level, quarter_start, sector, stage, dwellings`, one row per area, quarter,
sector and stage. `area_level` is `council` or `country`; `quarter_start` is the first day of the calendar quarter;
`sector` is `all`, `private`, `local_authority` or `housing_association`; `stage` is `starts`, `completions` or
`approvals`.

Edition: the dataset page's `Date updated`.

Guards: the header, every sector and stage known, whole numbers, no repeated key, quarters without a gap from 1996 Q3,
32 council areas each quarter, and the councils adding up to Scotland for every quarter, sector and stage.

Licence: Open Government Licence v3.0 (stated on the dataset page). Attribution: Scottish Government.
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
from loaders.sources import portals

SLUG = "new_build_housing_starts_and_completions"
TABLE = "scot_new_build"
HEADER = ["GeographyCode", "GeographyName", "GeographyType", "DateCode", "Measurement", "Units", "Value",
          "Housing Sector", "Build Type"]
COLUMNS = ["area_code", "area_name", "area_level", "quarter_start", "sector", "stage", "dwellings"]
SCHEMA = [(c, "DATE" if c == "quarter_start" else "INT64" if c == "dwellings" else "STRING") for c in COLUMNS]
LEVELS = {"Council Areas": "council", "Country": "country"}
SECTORS = {"All": "all", "Private": "private", "Local Authority": "local_authority",
           "Housing Association": "housing_association"}
STAGES = {"Starts": "starts", "Completions": "completions", "Approvals": "approvals"}
QUARTER = re.compile(r"(\d{4})-Q([1-4])")
COUNCILS = 32
SCOTLAND = "S92000003"
FIRST_QUARTER = (1996, 3)


def edition() -> str:
    return portals.scot_updated(portals.scot_page(SLUG), SLUG)


def quarter_start(code: str) -> date:
    match = QUARTER.fullmatch(code)
    if not match:
        raise ValueError(f"{code!r} is not a quarter like 2024-Q4")
    year, quarter = int(match.group(1)), int(match.group(2))
    return date(year, 3 * quarter - 2, 1)


def parse(text: str) -> list[list[str]]:
    reader = csv.reader(io.StringIO(text))
    checks.check_header(next(reader, []), HEADER, where=SLUG)
    out = []
    for row in reader:
        if len(row) != len(HEADER):
            raise ValueError(f"{SLUG}: a line has {len(row)} cells, expected {len(HEADER)}: {row[:4]}")
        code, name, kind, period, measurement, units, value, sector, stage = row
        if kind not in LEVELS:
            continue
        if (measurement, units) != ("Count", "Dwellings"):
            raise ValueError(f"{SLUG}: unexpected measurement {measurement!r} in {units!r}")
        if sector not in SECTORS or stage not in STAGES:
            raise ValueError(f"{SLUG}: unknown sector or stage {sector!r}, {stage!r}")
        where = f"{code} {period} {sector} {stage}"
        if not value.isdigit():
            raise ValueError(f"{where}: {value!r} is not a whole number")
        out.append([code, name, LEVELS[kind], quarter_start(period).isoformat(), SECTORS[sector], STAGES[stage], value])
    return out


def check(rows: list[list[str]]) -> None:
    checks.check_unique(rows, key=(0, 3, 4, 5), label="area, quarter, sector, stage")
    quarters = sorted({date.fromisoformat(r[3]) for r in rows})
    numbers = [q.year * 4 + (q.month - 1) // 3 for q in quarters]
    checks.check_periods(numbers, noun="quarter", show=lambda n: f"{n // 4}-Q{n % 4 + 1}",
                         first=FIRST_QUARTER[0] * 4 + FIRST_QUARTER[1] - 1)
    councils: dict[str, set] = defaultdict(set)
    sums: dict[tuple, int] = defaultdict(int)
    totals: dict[tuple, int] = {}
    for code, _, level, quarter, sector, stage, value in rows:
        if level == "council":
            councils[quarter].add(code)
            sums[(quarter, sector, stage)] += int(value)
        elif code == SCOTLAND:
            totals[(quarter, sector, stage)] = int(value)
    for quarter, codes in councils.items():
        if len(codes) != COUNCILS:
            raise ValueError(f"{quarter}: {len(codes)} council areas, expected {COUNCILS}")
    for key, total in totals.items():
        if sums[key] != total:
            raise ValueError(f"{key}: councils add up to {sums[key]}, Scotland is {total}")


def load(client, workdir: Path) -> dict[str, int]:
    url = portals.scot_download_url(portals.scot_page(SLUG), SLUG)
    rows = parse(portals.get_text(url))
    check(rows)
    target = write_csv([COLUMNS, *rows], Path(workdir) / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
