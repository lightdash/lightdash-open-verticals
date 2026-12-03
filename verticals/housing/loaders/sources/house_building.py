"""Ministry of Housing, Communities and Local Government house building: dwellings started and completed, by tenure.

Two OpenDocument workbooks on the gov.uk page `government/statistical-data-sets/live-tables-on-house-building`, found
through the gov.uk content API (see `govuk.py`) by the start of the attachment title:

  "Table 253: ..."   LiveTable253.ods   ANNUAL: one sheet per financial year, `FY_1980_81` to `FY_2025_26`
  "Table 253a: ..."  LiveTable253a.ods  QUARTERLY: one sheet per calendar quarter, `Q1_2005` to `Q2_2026`

Both are read with calamine (`sheets.read_sheet` and `sheets.read_workbook`). Quarters are calendar quarters: Q1 is
January to March (the sheet title says so), not a financial-year quarter. The sheets `Cover`, `Contents` and `Notes` are
skipped; any other sheet whose name does not parse as a period for its workbook raises.

The period is only in the sheet name (and its title), so each sheet is parsed and stacked. Table 253 has the header in row
4 and data from row 5; table 253a has the header in row 5 and a thirteenth `Notes` column that holds only note markers and
is not loaded. All twelve data headings are checked by position: `DCLG code`, `FormerONSCode`, `Current ONS code`,
`Authority data`, then Private Enterprise, Housing Association, Local Authority and All, each Starts then Completions. The
counts are whole numbers rounded to the nearest 10 ("totals may not equal the sum of component parts due to rounding").
There are no suppression markers or blanks in the real files; a marker or blank would load as empty, never zero.

The ministry says these building-control counts are not the fullest measure and undercount against the annual net
additional dwellings figure, which is the primary measure of housing supply (see `net_additional_dwellings`).

Raw columns: `area_code, publisher_code, area_name, area_level, period, period_type, tenure, stage, value`.

  area_code    the `Current ONS code`; empty for abolished councils (table 253 has 1,338 such rows in old years), for the
               group rows and for England on table 253 (table 253a gives England `E92000001`).
  publisher_code  the publisher's own `DCLG code` (for example `F0114`), empty where the sheet gives none (England on table 253,
               the group rows, counties). The publisher lists some councils twice in one period; the two rows differ only
               by this code, so it is loaded to tell them apart. England on table 253a has `0000`.
  area_name    the `Authority data` column, trimmed.
  area_level   `local_authority`, `county`, `england` or `other`, from the code prefix (E92 england, E10 and E11 county,
               E06 to E09 local_authority) and otherwise from the name: `England` is `england`; the group rows
               `Unitary Authorities`, `London Boroughs`, `Metropolitan Districts` and `Shire Districts` are `other`; every
               other code-less name is decided in the explicit table `mhclg.CODELESS` (75 names found by reading all four
               workbooks): 62 councils abolished or without a code in that period are `local_authority`; 11 inferred
               new-town development corporations (Aycliffe, Basildon, Bracknell, Central Lancashire, Harlow,
               Northampton, Peterlee, Redditch, Runcorn, Skelmersdale, Washington), the Greater London Council and
               Telford (cannot be told from the sheet) are `other`. A code-less name not in the table stops the load.
               The first 13 sheets of table 253a (Q1 2005 to Q1 2008) end in a line with no name and no code that repeats the England figures (it differs from the England
               row from Q2 2007): it is kept with an empty name and level `other`. No row is dropped, so counties,
               group rows and England sit beside the authorities: filter on `area_level` before summing, and sum one
               level at a time.
  period       `2025-26` for a financial year (`period_type` = `financial_year`, from table 253) or `2026-Q2` for a
               calendar quarter (`period_type` = `quarter`, from table 253a).
  tenure       `private_enterprise`, `housing_associations`, `local_authority` or `all`, from the heading.
  stage        `starts` or `completions`, from the heading.
  value        the count as published. `all` is the published total for the row; it can differ from the sum of the three
               tenures by rounding.

Councils the publisher lists twice in one period (found by reading both workbooks in full; every other name and code is
unique per period). Rows are told apart by `publisher_code`. `identical` means all eight counts are equal. A later model
must decide whether to add the two rows or keep one:

  Somerset block, annual 1980-81 to 2009-10 and quarterly 2005 Q1 to 2010 Q1 (every period). Two rows named `Sedgemoor`
    with code E07000188 (publisher codes N3210 and V3310) and two named `South Somerset` with E07000189 (X3215 and
    R3325), never identical. The N3210 and X3215 rows sit in the sheet's Shropshire block (former ONS codes 39UC and 39UD,
    in Shropshire's range) next to Bridgnorth and Shrewsbury and Atcham, so they look like Shropshire districts carrying
    Somerset names and codes; the V3310 and R3325 rows (40UC and 40UD) sit with Mendip and Taunton Deane and are the
    Somerset districts. Not confirmed with the publisher. E07000191 is likewise shared by `West Somerset` (H3320) and
    `South Shropshire` (K3225), two different districts with different figures (identical in one quarter only, 2007 Q2).
  Early annual sheets, no ONS code (the duplicate row is code-less): `Milton Keynes` (A0475 and B0420) 1980-81 to
    1991-92, identical in the first 3 years and different in the other 9; `Peterborough` (G0575 and R0525) 1980-81 to
    1989-90, identical in 2 of 10; `Warrington` (Q0640 and T0680) 1980-81 to 1989-90, identical in 3 of 10.
  Early annual sheets, a coded district and a code-less row of the same name (read as a new-town body, see area_level):
    `Basildon` 1980-81 to 1995-96 (2 of 16 identical), `Harlow` (3 of 10), `Northampton` (3 of 10), `Redditch` (3 of 10),
    the last three to 1989-90.
  The April 2009 reorganisation, 2009-10 and 2009 Q2 to 2010 Q1: `Bedford`, `County Durham`, `Shropshire` and
    `Wiltshire` appear as the new unitary (E06) and as the old district (E07) or county (E10) of the same name. They are
    different areas with different codes and figures, not double listings.
  `Ellesmere Port & Neston` in 2008-09 appears twice with the same publisher code and ONS code under two spellings
    (`&` and `and`) and different counts; the names differ so the key is unique.
These are KNOWN_REPEATS. Any other area code or name listed under two publisher codes in one period stops the load.

Edition label: the date the gov.uk page was last updated (the page is updated every quarter).

Guards: each workbook's `Cover` names its table (`Table 253:` or `Table 253a:`) and its span must end in the newest
period of the data; each sheet's title is checked against its sheet name (`2025-26` or `April to June 2026`); the
`Source:` line of every sheet must name the release (for example `2026 Q2`) that table 253a ends in, so a workbook from
an older release cannot sit beside a newer one; every header cell is checked by position; a value must be a whole
number, must not be empty (the real files have no blank or suppressed counts in either workbook, so a blank column
or marker stops the load; the thinnest (period, tenure, stage) still has 296 local authority codes with a value),
and no cell may sit beyond the header; periods run without a gap from 1980-81 and from 2005 Q1; every period must
have a value for at least 290 local authority codes (the real data gives 296 in the thinnest periods, 2023-24 onward, and
more before); no repeated (publisher code, area code, area name, period, tenure, stage); no area code or name under two publisher
codes in one period unless it is a known repeat; two sheets for the same period raise; a row with no code must be
England, a known group row or a name in `mhclg.CODELESS`, and a row with no name must have no code at all; and a calendar rule, below.
Nothing is replaced until both workbooks have been read and checked.

Calendar rule: the ministry publishes every quarter, 78 to 121 days after a quarter ends (for example 24 September 2026
for April to June 2026; the dates on the page since 2019 run from 3 October 2019 for Q2 to 29 January 2020 for Q3). The
newest quarter must be one whose end plus 135 days is on or after today, so April to June must be in the data by 12
November, July to September by 12 February, October to December by 15 May and January to March by 13 August; the newest
financial year must likewise be there once 31 March after it plus 135 days has passed. A late publisher will fail the
load until the table appears.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import govuk, http, mhclg

LANDING = "government/statistical-data-sets/live-tables-on-house-building"
TITLE_253 = "Table 253:"
TITLE_253A = "Table 253a:"
TABLE = "house_building"

HEADER = ["area_code", "publisher_code", "area_name", "area_level", "period", "period_type", "tenure", "stage", "value"]
SCHEMA = [(c, "INT64" if c == "value" else "STRING") for c in HEADER]
# Local authority codes that must carry a number in every period. The real files show 296 in the thinnest periods, so
# the floor sits just under that.
MIN_PERIOD_VALUES = 290
# The ministry has published 78 to 121 days after a quarter ends since 2019; the load allows two weeks more.
OBSERVED_MAX_LAG_DAYS = 121
LAG_SLACK_DAYS = 14
LATE_AFTER_DAYS = OBSERVED_MAX_LAG_DAYS + LAG_SLACK_DAYS
FRONT_SHEETS = {"cover", "contents", "notes"}
TITLE = "House building: permanent dwellings started and completed, by tenure and district, "
QUARTER_TEXT = {1: "January to March", 2: "April to June", 3: "July to September", 4: "October to December"}
HEADINGS = ["DCLG code", "FormerONSCode", "Current ONS code", "Authority data"]
MEASURES = [("private_enterprise", "starts"), ("housing_associations", "starts"), ("local_authority", "starts"),
            ("all", "starts"), ("private_enterprise", "completions"), ("housing_associations", "completions"),
            ("local_authority", "completions"), ("all", "completions")]
_PUBLISHED = {"private_enterprise": "Private Enterprise", "housing_associations": "Housing Association",
              "local_authority": "Local Authority", "all": "All"}
MEASURE_HEADINGS = [f"{_PUBLISHED[t]} {s.capitalize()}" for t, s in MEASURES]
FIRST = {"annual": 1980, "quarterly": 2005 * 4}
HEADER_ROW = {"annual": 3, "quarterly": 4}
SOURCE_ROW = {"annual": 2, "quarterly": 3}



class Repeat(NamedTuple):
    """An area code or name that the publisher lists under two publisher codes in the same period, in these periods."""

    field: str  # "code" or "name"
    value: str
    kind: str  # "annual" or "quarterly"
    first: int  # period number, see parse_sheet_name
    last: int


_Q = 4  # quarter numbers are year * 4 + quarter - 1
KNOWN_REPEATS = [
    # Shropshire districts listed under Somerset names and codes (see the module docstring), every period to 2009-10 / 2010 Q1
    *[Repeat(f, v, "annual", 1980, 2009) for f, v in (("code", "E07000188"), ("code", "E07000189"), ("code", "E07000191"),
                                                      ("name", "Sedgemoor"), ("name", "South Somerset"))],
    *[Repeat(f, v, "quarterly", 2005 * _Q, 2010 * _Q) for f, v in (("code", "E07000188"), ("code", "E07000189"),
                                                                    ("code", "E07000191"), ("name", "Sedgemoor"),
                                                                    ("name", "South Somerset"))],
    # Council and development corporation rows with the same name and no code, early annual sheets
    Repeat("name", "Milton Keynes", "annual", 1980, 1991),
    Repeat("name", "Peterborough", "annual", 1980, 1989),
    Repeat("name", "Warrington", "annual", 1980, 1989),
    Repeat("name", "Harlow", "annual", 1980, 1989),
    Repeat("name", "Northampton", "annual", 1980, 1989),
    Repeat("name", "Redditch", "annual", 1980, 1989),
    Repeat("name", "Basildon", "annual", 1980, 1995),
    # The April 2009 reorganisation: a new unitary and the old district or county of the same name, in the 2009 sheets
    *[Repeat("name", n, "annual", 2009, 2009) for n in ("Bedford", "County Durham", "Shropshire", "Wiltshire")],
    *[Repeat("name", n, "quarterly", 2009 * _Q + 1, 2010 * _Q) for n in ("Bedford", "County Durham", "Shropshire", "Wiltshire")],
]

_ANNUAL = (re.compile(r"FY_([0-9]{4})_([0-9]{2})"), re.compile(r"([0-9]{4})-([0-9]{2})"))
_QUARTER_A = re.compile(r"Q([0-9])_([0-9]{4})")
_QUARTER_B = re.compile(r"([0-9]{4}) Q([0-9])")
_RELEASE = re.compile(r"([0-9]{4}) Q([1-4])$")
_COVER_ANNUAL = re.compile(r"[0-9]{4}-[0-9]{2} to ([0-9]{4}-[0-9]{2})$")
_COVER_QUARTERLY = re.compile(r"[0-9]{4} Q[1-4] to Q([1-4]) ([0-9]{4})$")


def _today() -> date:
    return date.today()


def show_quarter(number: int) -> str:
    return f"{number // 4}-Q{number % 4 + 1}"


def quarter_end(number: int) -> date:
    year, q = divmod(number, 4)
    month = 3 * (q + 1)
    return date(year, month, 31 if month in (3, 12) else 30)


def parse_sheet_name(name: str, kind: str) -> tuple[str, str, int] | None:
    """(period, period_type, number) for a data sheet; None for Cover, Contents and Notes; anything else raises.

    `kind` is `annual` (table 253: `FY_2025_26`, also `2025-26`) or `quarterly` (table 253a: `Q2_2026`, also `2026 Q2`).
    The number is the first calendar year for a financial year and year * 4 + quarter - 1 for a quarter.
    """
    if name.strip().casefold() in FRONT_SHEETS:
        return None
    if kind == "annual":
        for pattern in _ANNUAL:
            match = pattern.fullmatch(name)
            if match:
                start, end = int(match.group(1)), int(match.group(2))
                if end != (start + 1) % 100:
                    raise ValueError(f"sheet {name!r}: {start} and {match.group(2)} are not consecutive years")
                return mhclg.show_year(start), "financial_year", start
        raise ValueError(f"sheet {name!r} is neither Cover, Contents or Notes nor a financial year like FY_2025_26")
    for pattern, year_group in ((_QUARTER_A, 2), (_QUARTER_B, 1)):
        match = pattern.fullmatch(name)
        if match:
            year, q = int(match.group(year_group)), int(match.group(3 - year_group))
            if not 1 <= q <= 4:
                raise ValueError(f"sheet {name!r}: quarter {q} is not 1 to 4")
            return f"{year}-Q{q}", "quarter", year * 4 + q - 1
    raise ValueError(f"sheet {name!r} is neither Cover, Contents or Notes nor a calendar quarter like Q2_2026")


def _title_for(period: str, kind: str) -> str:
    if kind == "annual":
        return TITLE + period
    year, q = period.split("-Q")
    return f"{TITLE}{QUARTER_TEXT[int(q)]} {year}"


def check_current(kind: str, newest: int, today: date) -> None:
    """Raise if `newest` (see `parse_sheet_name`) is behind the latest period the ministry has published by `today`."""
    if kind == "annual":
        required = today.year - 1  # 31 March of this year ends the financial year that started last year
        while date(required + 1, 3, 31) + timedelta(days=LATE_AFTER_DAYS) >= today:
            required -= 1
        label = mhclg.show_year
    else:
        required = today.year * 4 + (today.month - 1) // 3
        while quarter_end(required) + timedelta(days=LATE_AFTER_DAYS) >= today:
            required -= 1
        label = show_quarter
    if newest < required:
        raise ValueError(f"the newest {'financial year' if kind == 'annual' else 'quarter'} in the data is {label(newest)}, but by "
                         f"{today.isoformat()} the ministry has published {label(required)} (it has published up to {OBSERVED_MAX_LAG_DAYS} "
                         f"days after a period ends); a late publisher fails the load until the table appears")


def read_sheet(rows: list[list], sheet: str, kind: str) -> list[list[str]]:
    """Long rows [code, name, level, period, period type, tenure, stage, value] for one period sheet."""
    parsed = parse_sheet_name(sheet, kind)
    if parsed is None:
        raise ValueError(f"{sheet}: not a data sheet")
    period, period_type, _ = parsed
    hi = HEADER_ROW[kind]
    sheets.expect_prefix(rows, 0, 0, _title_for(period, kind), where=sheet)
    for col, text in enumerate(HEADINGS + MEASURE_HEADINGS):
        sheets.expect(rows, hi, col, text, where=sheet)
    width = len(HEADINGS) + len(MEASURE_HEADINGS)
    if kind == "quarterly":
        sheets.expect(rows, hi, width, "Notes", where=sheet)
    header_width = width + (1 if kind == "quarterly" else 0)
    out: list[list[str]] = []
    for number, raw in enumerate(rows[hi + 1:], start=hi + 2):
        cells = [sheets.clean(c) for c in raw]
        if not any(cells):
            continue
        if any(cells[header_width:]):
            raise ValueError(f"{sheet} row {number}: a value in column {sheets.column_letters(header_width)} or beyond the header; the layout has moved")
        cells += [""] * (header_width - len(cells))
        for col in range(len(HEADINGS), width):
            text = cells[col]
            if not text:
                raise ValueError(f"{sheet} {sheets.cell_ref(number - 1, col)}: empty value; the real files have no blank or suppressed "
                                 f"counts, so a blank or a marker means the layout or the publisher's rules changed")
            if not re.fullmatch(r"-?[0-9]+", text):
                raise ValueError(f"{sheet} {sheets.cell_ref(number - 1, col)}: {text!r} is not a whole number")
        dclg, code, name = cells[0], cells[2], cells[3]
        if not name:
            if dclg or code:
                raise ValueError(f"{sheet} row {number}: a row with no name carries the code {code or dclg!r}; the layout has moved")
            level = "other"
        else:
            level = mhclg.area_level(code, name)
        for (tenure, stage), col in zip(MEASURES, range(len(HEADINGS), width)):
            out.append([code, dclg, name, level, period, period_type, tenure, stage, cells[col]])
    if not out:
        raise ValueError(f"{sheet}: no data rows below the header")
    checks.check_unique(out, key=[1, 0, 2, 4, 6, 7], label="publisher code, area code, area name, period, tenure, stage")
    check_repeats(out, kind, parsed[2], sheet)
    valued = {r[0] for r in out if r[3] == "local_authority" and r[8] != ""}
    checks.check_minimum(valued, mhclg.AUTHORITY_CODE, minimum=MIN_PERIOD_VALUES, where=sheet, what="local authority value")
    return out


def check_repeats(rows: list[list[str]], kind: str, number: int, sheet: str) -> None:
    """Raise if an area code or name sits under two publisher codes in one period and that is not a known repeat."""
    for field, col in (("code", 0), ("name", 2)):
        groups: dict[str, dict[str, set[str]]] = {}
        for r in rows:
            if r[col]:
                group = groups.setdefault(r[col], {"publisher": set(), "names": set()})
                group["publisher"].add(r[1])
                group["names"].add(r[2])
        for value, group in groups.items():
            if len(group["publisher"]) < 2:
                continue
            if any(k.field == field and k.value == value and k.kind == kind and k.first <= number <= k.last for k in KNOWN_REPEATS):
                continue
            raise ValueError(f"{sheet}: area {field} {value!r} is listed under {sorted(group['names'])} with the publisher codes "
                             f"{sorted(group['publisher'])}; that is not a known repeat (see KNOWN_REPEATS)")


def _release(rows: list[list], kind: str, sheet: str) -> int:
    """The release (like `2026 Q2`) a sheet's `Source:` line names, as a quarter number."""
    row = SOURCE_ROW[kind]
    text = sheets.clean(rows[row][0]) if row < len(rows) and rows[row] else ""
    match = _RELEASE.search(text)
    if not text.startswith("Source:") or not match:
        raise ValueError(f"{sheet}: expected a 'Source:' line ending in a release like '2026 Q2' at {sheets.cell_ref(row, 0)}, found {text!r}")
    return int(match.group(1)) * 4 + int(match.group(2)) - 1


def read_workbook(path: Path, kind: str) -> tuple[list[list[str]], int, set[int]]:
    """All data rows of one workbook, its newest period number and the releases its sheets name."""
    book = sheets.read_workbook(path)
    table = TITLE_253 if kind == "annual" else TITLE_253A
    if "Cover" not in book:
        raise ValueError(f"{Path(path).name} has no sheet 'Cover'; it has {list(book)}")
    sheets.expect_prefix(book["Cover"], 0, 0, table, where="Cover")
    rows: list[list[str]] = []
    numbers: list[int] = []
    releases: set[int] = set()
    seen: dict[int, str] = {}
    for name, sheet_rows in book.items():
        parsed = parse_sheet_name(name, kind)
        if parsed is None:
            continue
        if parsed[2] in seen:
            raise ValueError(f"sheets {seen[parsed[2]]!r} and {name!r} are both {parsed[0]}")
        seen[parsed[2]] = name
        rows.extend(read_sheet(sheet_rows, name, kind))
        numbers.append(parsed[2])
        releases.add(_release(sheet_rows, kind, name))
    if not numbers:
        raise ValueError(f"{Path(path).name} has no data sheets; it has {list(book)}")
    noun, show = ("financial year", mhclg.show_year) if kind == "annual" else ("quarter", show_quarter)
    checks.check_periods(numbers, noun=noun, show=show, first=FIRST[kind])
    newest = max(numbers)
    cover = sheets.clean(book["Cover"][0][0])
    if kind == "annual":
        span = _COVER_ANNUAL.search(cover)
        said = span.group(1) if span else None
        ok = said == mhclg.show_year(newest)
    else:
        span = _COVER_QUARTERLY.search(cover)
        said = f"Q{span.group(1)} {span.group(2)}" if span else None
        ok = bool(span) and int(span.group(2)) * 4 + int(span.group(1)) - 1 == newest
    if not ok:
        raise ValueError(f"Cover: the title {cover!r} ends in {said}, but the newest {noun} in the data is {show(newest)}")
    return rows, newest, releases


def _files() -> tuple[govuk.Attachment, govuk.Attachment]:
    items = govuk.attachments(LANDING)
    return (govuk.find_attachment(items, title_startswith=TITLE_253),
            govuk.find_attachment(items, title_startswith=TITLE_253A))


def edition() -> str:
    _files()
    return govuk.updated_at(LANDING)


def convert(file_253: Path, file_253a: Path, target: Path, *, today: date | None = None) -> Path:
    """Read both workbooks, check them and write them stacked as a CSV with a header row."""
    quarterly, newest_quarter, quarterly_releases = read_workbook(file_253a, "quarterly")
    annual, newest_year, annual_releases = read_workbook(file_253, "annual")
    for label, releases in (("table 253a", quarterly_releases), ("table 253", annual_releases)):
        for release in releases:
            if release != newest_quarter:
                raise ValueError(f"{label} has sheets from the {show_quarter(release)} release but table 253a runs to "
                                 f"{show_quarter(newest_quarter)}; the two files are from different releases")
    today = today or _today()
    check_current("quarterly", newest_quarter, today)
    check_current("annual", newest_year, today)
    return sheets.write_csv([HEADER, *annual, *quarterly], target)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    attachment_253, attachment_253a = _files()
    file_253 = http.download(attachment_253.url, workdir / "253.ods")
    file_253a = http.download(attachment_253a.url, workdir / "253a.ods")
    target = convert(file_253, file_253a, workdir / "house_building.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
