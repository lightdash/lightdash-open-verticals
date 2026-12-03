"""Ministry of Justice mortgage and landlord possession statistics, by local authority.

Published quarterly in the gov.uk collection `government/collections/mortgage-and-landlord-possession-statistics`,
one page per release (for example `...-july-to-september-2026`). The newest page is found through the gov.uk
content API (see `govuk.py`); its attachment named `Main_CSVs.zip` holds three members, of which only this is used:

  LA CSV.csv      one row per quarter, possession type, possession action and local authority

Layout of `LA CSV.csv` (UTF-8, header on row 1, nothing above or below the data, about 540,000 rows):

  year, quarter, possession_type, possession_action, la_code, local_authority, county_ua, region, value

`year` is the calendar year and `quarter` is Q1 to Q4 (calendar quarters, so Q3 is July to September). The
publisher's columns are loaded as they are, in file order, with the names already lower case with underscores.
Types are year and value as whole numbers and every other column as text.

Zero counts are absent rows. The file never holds a `value` of zero, so a missing combination of quarter, type,
action and local authority means zero, not unknown. Raw keeps them absent; anything that needs zeros fills them
downstream. `value` is always a whole number of 1 or more and there are no suppression markers.

Categories seen in the real file: possession_type is Accelerated_Landlord, Mortgage, Other, Private_Landlord or
Social_Landlord; possession_action is Claims, Other, Outright_Orders, Repossessions, Suspended_Orders or Warrants.

Natural key: year, quarter, possession_type, possession_action, la_code. Names are not part of the key, because
a code can carry two names in one quarter (E07000246 is both "Somerset West and Taunton" and "Somerset" in 2019 Q4).
The key is unique in the real file, including the rows with code `1000` ("Not Identified") and the six rows with a
blank code and blank names. Those rows are kept as published. The series mixes boundary vintages, so older quarters
use councils that were later abolished; mapping to current authorities happens in dbt.

Edition label: the quarter in the release page path (`july-to-september-2026`), not the page's update time, which
moves whenever an unrelated attachment is added.

Guards: the series must start at 2003 Q1 and run without a gap, the newest quarter in the data must be the release's
quarter, the release's quarter must not have ended more than two quarters before today, only the known possession types
and actions may appear (a new one stops the load; `Other` is allowed but not required, every other type and action must
be present and every action in the newest quarter), the zip must hold `LA CSV.csv` exactly once, the natural key must be unique, every row must have the header's width and a whole-number value, and the
newest quarter must hold at least 300 distinct local authority codes. Nothing is replaced until all of them pass.
"""

from __future__ import annotations

import calendar
import csv
import re
import zipfile
from datetime import date
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_minimum, check_periods, check_unique
from loaders.sources import govuk, http

COLLECTION = "government/collections/mortgage-and-landlord-possession-statistics"
TITLE_PREFIX = "Mortgage and landlord possession statistics"
ZIP_NAME = "Main_CSVs.zip"
MEMBER = "LA CSV.csv"
TABLE = "moj_possessions"

HEADER = ["year", "quarter", "possession_type", "possession_action", "la_code", "local_authority",
          "county_ua", "region", "value"]
SCHEMA: Schema = [(name, "INT64" if name in ("year", "value") else "STRING") for name in HEADER]
KEY = [0, 1, 2, 3, 4]
MIN_AREAS = 300
FIRST_QUARTER = (2003, 1)
KNOWN_TYPES = {"Accelerated_Landlord", "Mortgage", "Other", "Private_Landlord", "Social_Landlord"}
KNOWN_ACTIONS = {"Claims", "Other", "Outright_Orders", "Repossessions", "Suspended_Orders", "Warrants"}
MAIN_TYPES = KNOWN_TYPES - {"Other"}
MAIN_ACTIONS = KNOWN_ACTIONS - {"Other"}
LA_CODE = r"[EW]0[6-9][0-9]{6}"

_QUARTERS = {"january-to-march": 1, "april-to-june": 2, "july-to-september": 3, "october-to-december": 4}
_SLUG = re.compile(r"-((?:january-to-march|april-to-june|july-to-september|october-to-december)-(\d{4}))$")


def _today() -> date:
    return date.today()


def release_quarter(page_path: str) -> tuple[int, int]:
    """(year, quarter number) named at the end of a release page path."""
    match = _SLUG.search(page_path)
    if not match:
        raise LookupError(f"release page {page_path} names no quarter at the end of its path")
    return int(match.group(2)), _QUARTERS[match.group(1).rsplit("-", 1)[0]]


def _label(page_path: str) -> str:
    release_quarter(page_path)  # raises when there is no quarter
    return _SLUG.search(page_path).group(1)


def newest_release() -> str:
    return govuk.latest_release(COLLECTION, title_startswith=TITLE_PREFIX)


def edition() -> str:
    return _label(newest_release())


def _show(number: int) -> str:
    return f"{number // 4} Q{number % 4 + 1}"


def check_categories(rows: list[list[str]], quarters: list[int], newest: int) -> None:
    """Raise if a possession type or action appears that is not known, or a main one has gone.

    A new category must stop the load so someone decides how to treat it. `Other` is allowed but never
    required (six rows in 2019 to 2022 for the action, a few in 2022 for the type). Every main action must
    also appear in the newest quarter.
    """
    for column, name, known, main in ((2, "possession_type", KNOWN_TYPES, MAIN_TYPES),
                                      (3, "possession_action", KNOWN_ACTIONS, MAIN_ACTIONS)):
        seen = {r[column] for r in rows}
        if seen - known:
            raise ValueError(f"{MEMBER}: {name} values added: {sorted(seen - known)}; known values are {sorted(known)}")
        if main - seen:
            raise ValueError(f"{MEMBER}: {name} values missing: {sorted(main - seen)}")
    latest = {r[3] for r, q in zip(rows, quarters) if q == newest}
    if MAIN_ACTIONS - latest:
        raise ValueError(f"{MEMBER}: {_show(newest)} has no possession_action {sorted(MAIN_ACTIONS - latest)}")


def check_release_current(release: tuple[int, int], today: date) -> None:
    """Raise if the release's quarter ended more than two quarters (six months) before `today`.

    The edition label and the release quarter both come from the same page, so on their own they cannot show
    that the page is an old one.
    """
    month = release[1] * 3 + 6  # the sixth month after the quarter's last month
    year = release[0] + (month - 1) // 12
    month = (month - 1) % 12 + 1
    limit = date(year, month, calendar.monthrange(year, month)[1])
    if today > limit:
        raise ValueError(f"release for {release[0]} Q{release[1]} ended more than two quarters before {today.isoformat()}")


def read_possessions(lines, *, release: tuple[int, int], min_areas: int = MIN_AREAS,
                     first: tuple[int, int] = FIRST_QUARTER) -> tuple[list[list[str]], tuple[int, int]]:
    """Check every row of `LA CSV.csv` and return (rows without the header, newest (year, quarter))."""
    reader = csv.reader(lines)
    header = [cell.strip().lstrip("﻿") for cell in next(reader, [])]
    for position, expected in enumerate(HEADER):
        found = header[position] if position < len(header) else None
        if found != expected:
            raise ValueError(f"{MEMBER}: column {position + 1} should be {expected}, found {found}")
    if len(header) != len(HEADER):
        raise ValueError(f"{MEMBER}: header has {len(header)} columns, expected {len(HEADER)}")
    rows = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(HEADER):
            raise ValueError(f"{MEMBER}: line {reader.line_num} has {len(row)} cells, the header has {len(HEADER)}")
        if not re.fullmatch(r"[0-9]{4}", row[0]):
            raise ValueError(f"{MEMBER}: line {reader.line_num}: year {row[0]!r} is not a four-digit year")
        if row[1] not in ("Q1", "Q2", "Q3", "Q4"):
            raise ValueError(f"{MEMBER}: line {reader.line_num}: quarter {row[1]!r} is not Q1 to Q4")
        if not re.fullmatch(r"[0-9]+", row[8]):
            raise ValueError(f"{MEMBER}: line {reader.line_num}: value {row[8]!r} is not a whole number")
        rows.append(row)
    if not rows:
        raise ValueError(f"{MEMBER} holds no data rows")

    quarters = [int(r[0]) * 4 + int(r[1][1]) - 1 for r in rows]
    check_periods(quarters, noun="quarter", show=_show, first=first[0] * 4 + first[1] - 1)
    newest = max(quarters)
    wanted = release[0] * 4 + release[1] - 1
    if newest != wanted:
        raise ValueError(f"{MEMBER}: newest quarter in the data is {_show(newest)}, but the release is for {_show(wanted)}")
    check_categories(rows, quarters, newest)
    check_unique(rows, key=KEY, label="year, quarter, possession type, possession action, local authority code")
    newest_codes = {r[4] for r, q in zip(rows, quarters) if q == newest}
    check_minimum(newest_codes, LA_CODE, minimum=min_areas, where=f"{MEMBER} {_show(newest)}", what="local authority code")
    return rows, (newest // 4, newest % 4 + 1)


def load(client, workdir: Path) -> dict[str, int]:
    page = newest_release()
    check_release_current(release_quarter(page), _today())
    attachment = govuk.find_attachment(govuk.attachments(page), filename=ZIP_NAME)
    archive = http.download(attachment.url, workdir / ZIP_NAME)

    # Read and check the whole file before anything is replaced in the warehouse.
    target = workdir / "moj_possessions.csv"
    with zipfile.ZipFile(archive) as z:
        found = z.namelist().count(MEMBER)
        if found != 1:
            raise LookupError(f"{found} files named {MEMBER} in {ZIP_NAME}, expected one: {z.namelist()}")
        with z.open(MEMBER) as source, target.open("wb") as out:
            while chunk := source.read(8 * 1024 * 1024):
                out.write(chunk)
    with target.open(newline="", encoding="utf-8") as handle:
        read_possessions(handle, release=release_quarter(page), min_areas=MIN_AREAS, first=FIRST_QUARTER)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
