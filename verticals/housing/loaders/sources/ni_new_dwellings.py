"""Northern Ireland new dwelling starts and completions by council and quarter, from the Department of Finance.

Building control records of new homes started and completed, published quarterly by the Department of Finance
(Northern Ireland) as Open Data NI files and listed on data.gov.uk in the packages
`northern-ireland-new-dwelling-starts` and `northern-ireland-new-dwelling-completions`. The files loaded are
"New dwelling starts by LGD" and "New dwelling completions by LGD": one row per council (eleven, plus a `Total ...`
row) and one column per quarter (`Q2 2015` onwards, the first quarter of the eleven councils), with the header cell
`Quarter Year`. The file name changes each quarter (`...-q2-2015-q3-2025.csv`), so it is found by its title. The older
files on the 26 councils before April 2015 are not loaded.

Raw columns: `area_code, area_name, quarter_start, stage, dwellings`, long, one row per council, quarter and stage
(`starts` or `completions`). Councils are coded through `ni_councils`; the total row is checked, then dropped.

Edition: the newer `last_modified` of the two files on data.gov.uk.

Guards: exactly one file of each title, the `Quarter Year` header, quarter labels in order without a gap from Q2 2015,
whole numbers, eleven councils each once, the councils adding up to the total row in every quarter, and both files
ending on the same quarter.

Licence: Open Government Licence v3.0 (stated on data.gov.uk). Attribution: Department of Finance (Northern Ireland),
Building Control.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sheets import write_csv
from loaders.sources import ni_councils, portals

TABLE = "ni_new_dwellings"
FILES = {
    "starts": ("northern-ireland-new-dwelling-starts", "New dwelling starts by LGD"),
    "completions": ("northern-ireland-new-dwelling-completions", "New dwelling completions by LGD"),
}
COLUMNS = ["area_code", "area_name", "quarter_start", "stage", "dwellings"]
SCHEMA = [(c, "DATE" if c == "quarter_start" else "INT64" if c == "dwellings" else "STRING") for c in COLUMNS]
LABEL = re.compile(r"Q([1-4]) (\d{4})")
FIRST_QUARTER = (2015, 2)


def _file(stage: str) -> dict:
    package, name = FILES[stage]
    return portals.ckan_pick(portals.ckan_resources(package), name, package=package)


def edition() -> str:
    return max(_file(stage)["last_modified"] for stage in FILES)


def quarter_start(label: str) -> date:
    match = LABEL.fullmatch(label.strip())
    if not match:
        raise ValueError(f"{label!r} is not a quarter like Q3 2025")
    quarter, year = int(match.group(1)), int(match.group(2))
    return date(year, 3 * quarter - 2, 1)


def parse(text: str, *, stage: str) -> list[list[str]]:
    rows = [row for row in csv.reader(io.StringIO(text)) if any(cell.strip() for cell in row)]
    header = [cell.strip() for cell in rows[0]]
    if header[0] != "Quarter Year":
        raise ValueError(f"{stage}: first header cell is {header[0]!r}, expected 'Quarter Year'")
    quarters = [quarter_start(label) for label in header[1:]]
    numbers = [q.year * 4 + (q.month - 1) // 3 for q in quarters]
    if numbers != sorted(numbers):
        raise ValueError(f"{stage}: quarters are not in order")
    checks.check_periods(numbers, noun="quarter", show=lambda n: f"Q{n % 4 + 1} {n // 4}",
                         first=FIRST_QUARTER[0] * 4 + FIRST_QUARTER[1] - 1)
    out, total = [], None
    for row in rows[1:]:
        if len(row) != len(header):
            raise ValueError(f"{stage}: a line has {len(row)} cells, expected {len(header)}: {row[:2]}")
        name, *cells = (cell.strip() for cell in row)
        for cell in cells:
            if not cell.isdigit():
                raise ValueError(f"{stage}, {name}: {cell!r} is not a whole number")
        if name.lower().startswith("total"):
            total = [int(c) for c in cells]
            continue
        code, standard = ni_councils.code_for(name)
        out += [[code, standard, q.isoformat(), stage, c] for q, c in zip(quarters, cells)]
    if total is None:
        raise ValueError(f"{stage}: no total row")
    councils = {r[0] for r in out}
    if len(councils) != len(ni_councils.CODES):
        raise ValueError(f"{stage}: {len(councils)} councils, expected {len(ni_councils.CODES)}")
    for i, q in enumerate(quarters):
        added = sum(int(r[4]) for r in out if r[2] == q.isoformat())
        if added != total[i]:
            raise ValueError(f"{stage} {q}: councils add up to {added}, the total row is {total[i]}")
    return out


def check(rows: list[list[str]]) -> None:
    checks.check_unique(rows, key=(0, 2, 3), label="council, quarter, stage")
    newest = {stage: max(r[2] for r in rows if r[3] == stage) for stage in FILES}
    if len(set(newest.values())) != 1:
        raise ValueError(f"the files end on different quarters: {newest}")


def load(client, workdir: Path) -> dict[str, int]:
    rows = []
    for stage in FILES:
        rows += parse(portals.get_text(_file(stage)["url"]), stage=stage)
    check(rows)
    target = write_csv([COLUMNS, *rows], Path(workdir) / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
