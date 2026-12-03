"""Ministry of Housing, Communities and Local Government net additional dwellings, by local authority in England.

Two OpenDocument workbooks on the gov.uk page `government/statistical-data-sets/live-tables-on-net-supply-of-housing`,
found through the gov.uk content API (see `govuk.py`) by the start of the attachment title:

  "Table 122: ..."  Live_Table_122.ods  net additional dwellings by authority, one column per financial year
  "Table 123: ..."  Live_Table_123.ods  the components of net supply by authority, one sheet per financial year

Both are read with calamine (`sheets.read_sheet`), like the council tax workbooks from the same publisher. Net additional
dwellings is the ministry's headline measure of housing supply: the change in the number of homes over a year. The
quarterly building starts and completions in `house_building` count only what building control sees and undercount
against it (see that loader).

Table 122 (`net_additional_dwellings`): sheet `LT_122` (`LT122_b` repeats it grouped under combined authorities and is not
loaded). Title in row 1, header in row 5, data from row 6, wide by year `2001-02` ... `2025-26`. Year headers carry note
markers (`2025-26 [p] [note 19]`), which are stripped. `[x]` (not available, mostly years before an authority existed)
becomes an empty value. Values before 2021-22 are not whole numbers (a Census 2021 adjustment is spread across the
decade) and are kept as published.

Table 123 (`net_additional_dwellings_components`): one sheet per year `2012-13` ... `2025-26`; the sheets `Contents`,
`Cover` and `Notes` are skipped and any other sheet that is not a year raises. The layout moves between years: the header
(first heading `DCLG code`) is on row 3 up to 2022-23 and row 4 from 2023-24, and the sheet has 11 columns in 2012-13,
17 to 18 from 2015-16 and 26 to 27 from 2020-21. The header is found by looking for `DCLG code` in column A within the
first six rows and every column is read by its heading, compared without case, spaces or line breaks. A heading with no
name below stops the load, so a new column cannot load under a guessed name. The same component twice in a sheet raises.

Raw columns: `area_code, publisher_code, area_name, area_level, financial_year, value` for table 122 and the same plus
`component` for table 123 (before `value`).

  publisher_code the publisher's own `DCLG code` (for example `F0114`), empty for England, counties and the group rows.

  area_code      the `Current ONS code`. Group rows (below) and a row with no code carry an empty code.
  area_name      the `Authority data` column, trimmed.
  area_level     from the code prefix (E92 `england`, E10 and E11 `county`, E06 to E09 `local_authority`), else `other`
                 for the group rows that total other rows: `Unitary Authorities`, `London Boroughs`, `Metropolitan
                 Districts`, `Non-metropolitan Districts` (table 122) and `Shire Districts` (table 123). On table 122
                 the sheet's own `Geography type` must agree with the code or the load stops. The group rows are kept,
                 never dropped, so sums over `local_authority` must not include them. Counties are in both tables and
                 districts below them are too, so sum one level at a time. Abolished districts keep their rows and
                 codes in table 122 (a council that no longer exists is empty in later years).
  financial_year `2025-26` form (table 122 from the year header, table 123 from the sheet name).
  component      table 123 only. A plain name for the published heading. The first six are the main flows. `net_additions`
                 is their net result: new_build_completions + net_conversions + net_change_of_use +
                 net_other_gains_and_losses - demolitions + adjustment_to_census_2021 (absent from 2021-22 on). The
                 `pdr_`, `new_build_pdr_` and `demolitions_pdr` components are "of which" splits of the flow above them
                 (permitted development rights) and are already inside it: do not add them to the main flows.

  Published heading                                          component
  New build                                                  new_build_completions
  Of which under PDR: building upwards to create dwelling
    houses on detached blocks of flats                       new_build_pdr_upwards_detached_flats
    ... on detached commercial or mixed-use buildings        new_build_pdr_upwards_detached_commercial
    ... on commercial or mixed-use buildings in a terrace    new_build_pdr_upwards_terraced_commercial
    ... on dwelling houses in a terrace                      new_build_pdr_upwards_terraced_houses
    ... on detached dwelling houses                          new_build_pdr_upwards_detached_houses
  Of which under PDR: demolition of buildings and
    construction of dwelling houses                          new_build_pdr_demolition_and_construction
  Of which under PDR: unspecified [(new build)]              new_build_pdr_unspecified
  Of which under PDR: total [(new build)]                    new_build_pdr_total
  Net conversions                                            net_conversions
  Net change of use                                          net_change_of_use
  Of which under PDR: agricultural to residential            pdr_agricultural_to_residential
  Of which under PDR: office to residential                  pdr_office_to_residential
  Of which under PDR: storage to residential                 pdr_storage_to_residential
  Of which under PDR: light industrial use to residential    pdr_light_industrial_to_residential
  Of which under PDR: commercial, business and service to
    residential                                              pdr_commercial_business_service_to_residential
  Of which under PDR: any other to residential               pdr_any_other_to_residential
  Of which under PDR: unspecified to residential             pdr_unspecified_to_residential
  Of which under PDR: total to residential                   pdr_total_to_residential
  Net other gains and losses                                 net_other_gains_and_losses
  Demolitions                                                demolitions
  Of which under PDR [: demolitions]                         demolitions_pdr
  Adjustment to Census 2021                                  adjustment_to_census_2021
  Net additions                                              net_additions

  `demolitions` is a positive count of homes lost and is subtracted in `net_additions`.
  value          the number as published, empty when the cell is blank or `[x]`, never zero.

Edition label: the date the gov.uk page was last updated. The tables hold the year just ended, published in November.

Guards: every title is checked (the table number on each `Cover`, the table's own title, and on table 123 the year in
each sheet's title against the sheet name); the span in each title and cover must end in the newest year of the data; both
tables must end in the same year; every header cell is checked by position (table 122) or by heading (table 123); a value
must be a plain number and no cell may sit beyond the header or under a blank heading; the years run without a gap from
2001-02 (table 122) and 2012-13 (table 123); every year must have a value for at least 290 local authority codes (the
real files give 296 for the thinnest years, 2023-24 to 2025-26, and 309 or more earlier, so a truncated or blank year
stops the load); no repeated (area code, publisher code, area name, year [, component]); and every year must have a value for at least 290 local authority codes for each main flow of table 123 (`new_build_completions`,
`net_conversions`, `net_change_of_use`, `net_other_gains_and_losses`, `demolitions`, `net_additions`; the real minimum is
296, in 2023-24), so one blank column stops the load; England's main flows must add up to its `net_additions` in every
year of table 123 within one dwelling (adjustment included in the years that have it); "of which" splits are mapped
only inside their own block; and a calendar rule, below. Nothing is replaced
until both workbooks have been read and checked.

Calendar rule: the ministry publishes in November (7 to 29 November in every year from 2013 to 2026; 26 November 2026 for
2025-26, next update November 2027). From 1 December of a year the newest year in the data must be the one that
November's release covered, so on 1 December 2027 a workbook still ending in 2025-26 stops the load. A late publisher will
fail the load until the tables appear.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import govuk, http, mhclg

LANDING = "government/statistical-data-sets/live-tables-on-net-supply-of-housing"
TITLE_122 = "Table 122:"
TITLE_123 = "Table 123:"
TABLE_122 = "net_additional_dwellings"
TABLE_123 = "net_additional_dwellings_components"

HEADER_122 = ["area_code", "publisher_code", "area_name", "area_level", "financial_year", "value"]
HEADER_123 = ["area_code", "publisher_code", "area_name", "area_level", "financial_year", "component", "value"]
SCHEMA_122 = [(c, "FLOAT64" if c == "value" else "STRING") for c in HEADER_122]
SCHEMA_123 = [(c, "FLOAT64" if c == "value" else "STRING") for c in HEADER_123]

SHEET_122 = "LT_122"
HEADER_ROW_122 = 4
FIRST_YEAR_122 = 2001
FIRST_YEAR_123 = 2012
# Local authority codes that must carry a number in every year. The real files show 296 in the thinnest years and
# 309 or more before, so the floor sits just under that.
MIN_YEAR_VALUES = 290
FRONT_SHEETS = {"cover", "contents", "notes"}
IDENTIFIERS_122 = ["Geography type", "DCLG code", "Former ONS code", "Current ONS code", "Authority data"]
IDENTIFIERS_123 = ["DCLG code", "Former ONS code", "Current ONS code", "Authority data"]
GEOGRAPHY_122 = {"country": "england", "county": "county", "metropolitan county": "county",
                 "unitary authority": "local_authority", "london borough": "local_authority",
                 "metropolitan district": "local_authority", "non-metropolitan district": "local_authority"}

_UPWARDS = "of which under pdr: building upwards to create dwelling houses on "
# Main flows, by published heading (lower case, spaces collapsed, see mhclg.heading) -> component name.
MAIN_COMPONENTS = {
    "new build": "new_build_completions",
    "net conversions": "net_conversions",
    "net change of use": "net_change_of_use",
    "net other gains and losses": "net_other_gains_and_losses",
    "demolitions": "demolitions",
    "adjustment to census 2021": "adjustment_to_census_2021",
    "net additions": "net_additions",
}
# "Of which" splits, by (the main flow they sit under, exact published heading). A split is read only inside its own
# block, so a heading that moves to another block stops the load instead of loading under the wrong name.
SPLIT_COMPONENTS = {
    ("new_build_completions", _UPWARDS + "detached blocks of flats"): "new_build_pdr_upwards_detached_flats",
    ("new_build_completions", _UPWARDS + "detached commercial or mixed-use buildings"): "new_build_pdr_upwards_detached_commercial",
    ("new_build_completions", _UPWARDS + "commercial or mixed-use buildings in a terrace"): "new_build_pdr_upwards_terraced_commercial",
    ("new_build_completions", _UPWARDS + "dwelling houses in a terrace"): "new_build_pdr_upwards_terraced_houses",
    ("new_build_completions", _UPWARDS + "detached dwelling houses"): "new_build_pdr_upwards_detached_houses",
    ("new_build_completions", "of which under pdr: demolition of buildings and construction of dwelling houses"): "new_build_pdr_demolition_and_construction",
    ("new_build_completions", "of which under pdr: unspecified"): "new_build_pdr_unspecified",
    ("new_build_completions", "of which under pdr: unspecified (new build)"): "new_build_pdr_unspecified",
    ("new_build_completions", "of which under pdr: total"): "new_build_pdr_total",
    ("new_build_completions", "of which under pdr: total (new build)"): "new_build_pdr_total",
    ("net_change_of_use", "of which under pdr: agricultural to residential"): "pdr_agricultural_to_residential",
    ("net_change_of_use", "of which under pdr: office to residential"): "pdr_office_to_residential",
    ("net_change_of_use", "of which under pdr: storage to residential"): "pdr_storage_to_residential",
    ("net_change_of_use", "of which under pdr: light industrial use to residential"): "pdr_light_industrial_to_residential",
    ("net_change_of_use", "of which under pdr: commercial, business and service to residential"): "pdr_commercial_business_service_to_residential",
    ("net_change_of_use", "of which under pdr: any other to residential"): "pdr_any_other_to_residential",
    ("net_change_of_use", "of which under pdr: unspecified to residential"): "pdr_unspecified_to_residential",
    ("net_change_of_use", "of which under pdr: total to residential"): "pdr_total_to_residential",
    ("demolitions", "of which under pdr"): "demolitions_pdr",
    ("demolitions", "of which under pdr: demolitions"): "demolitions_pdr",
}
# The flows every year must carry numbers for, for enough authorities, and that add up for England
MAIN_FLOWS = ["new_build_completions", "net_conversions", "net_change_of_use", "net_other_gains_and_losses", "demolitions",
              "net_additions"]
SUM_TOLERANCE = 1.0

_TITLE_122 = re.compile(r"net additional dwellings by local authority district, england ([0-9]{4}-[0-9]{2}) to ([0-9]{4}-[0-9]{2})")
_TITLE_123 = re.compile(r"(?:table 123 )?housing supply; net additional dwellings, component flows of, by local authority "
                        r"district, england, ([0-9]{4}-[0-9]{2})")
_SPAN = re.compile(r"([0-9]{4}-[0-9]{2}) to ([0-9]{4}-[0-9]{2})$")


def _today() -> date:
    return date.today()


def sheet_year(name: str) -> int | None:
    """First calendar year of a year sheet like `2025-26`; None for the front sheets; anything else raises."""
    if name.strip().casefold() in FRONT_SHEETS:
        return None
    try:
        return mhclg.year_start(name)
    except ValueError:
        raise ValueError(f"sheet {name!r} is neither Cover, Contents or Notes nor a financial year like 2025-26") from None


def check_current(newest: int, today: date) -> None:
    """Raise if `newest` (first calendar year, 2025 for 2025-26) is behind the latest year the ministry has published.

    The release covering 2025-26 comes in November 2026 (7 to 29 November in every year since 2013), so from 1 December
    of a year the newest year in the data must be the one ending that year.
    """
    due_end = today.year if today >= date(today.year, 12, 1) else today.year - 1
    required = due_end - 1
    if newest < required:
        raise ValueError(f"the newest year in the data is {mhclg.show_year(newest)}, but by {today.isoformat()} the ministry has "
                         f"published {mhclg.show_year(required)} (it publishes each November); a late publisher fails the load until "
                         f"the tables appear")


def check_years(rows: list[list[str]], *, first: int, where: str, year_col: int = 4) -> None:
    """Years run from `first` without a gap."""
    starts = sorted({mhclg.year_start(r[year_col]) for r in rows})
    try:
        checks.check_periods(starts, noun="year", show=mhclg.show_year, first=first)
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None


def check_rows_122(rows: list[list[str]]) -> None:
    checks.check_unique(rows, key=[0, 1, 2, 4], label="area code, publisher code, area name, financial year")


def check_rows_123(rows: list[list[str]]) -> None:
    checks.check_unique(rows, key=[0, 1, 2, 4, 5], label="area code, publisher code, area name, financial year, component")


def _check_value(raw: list, header: list[str], skip: set[int], number: int, where: str) -> None:
    for col, cell in enumerate(raw):
        text = sheets.clean(cell)
        if not text or col in skip:
            continue
        if col >= len(header) or not header[col]:
            raise ValueError(f"{where} row {number}: a value in column {sheets.column_letters(col)} that has no heading; the layout has moved")
        checks.number(text, where=f"{where} {sheets.cell_ref(number - 1, col)}")


def read_122(rows: list[list]) -> list[list[str]]:
    """Long rows [code, name, level, financial year, value] from sheet `LT_122`."""
    where = SHEET_122
    sheets.expect_prefix(rows, 0, 0, "Net additional dwellings by local authority district, England", where=where)
    for col, text in enumerate(IDENTIFIERS_122):
        sheets.expect(rows, HEADER_ROW_122, col, text, where=where)
    header = [sheets.clean(c) for c in rows[HEADER_ROW_122]]
    ids = list(range(len(IDENTIFIERS_122)))
    for number, raw in enumerate(rows[HEADER_ROW_122 + 1:], start=HEADER_ROW_122 + 2):
        _check_value(raw, header, set(ids), number, where)
    try:
        long = list(sheets.unpivot(rows, header_row=HEADER_ROW_122, id_cols=ids, value_name="value", period_name="financial year",
                                   period=r"[0-9]{4}-[0-9]{2}"))
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None
    if not long:
        raise ValueError(f"{where}: no data rows below the header")
    years = [h for h in header[len(ids):] if h]
    title = mhclg.heading(rows[0][0])
    span = _TITLE_122.fullmatch(title)
    if not span:
        raise ValueError(f"{where}: the title {sheets.clean(rows[0][0])!r} does not give the span of years")
    if (span.group(1), span.group(2)) != (years[0], years[-1]):
        raise ValueError(f"{where}: the title says the table runs {span.group(1)} to {span.group(2)} but the year columns run "
                         f"{years[0]} to {years[-1]}")
    out = []
    for *identifiers, label, value in long:
        geography, dclg, _former, code, name = identifiers
        if not name:
            raise ValueError(f"{where}: a row has no authority name (code {code!r})")
        expected = GEOGRAPHY_122.get(geography.casefold())
        if expected is None:
            raise ValueError(f"{where}: unknown Geography type {geography!r} on {name!r}")
        level = mhclg.area_level(code, name)
        if level not in ("other", expected):
            raise ValueError(f"{where}: {name!r} has Geography type {geography!r} (a {expected}) but its code {code!r} makes it a {level}")
        mhclg.year_start(label)
        out.append([code, dclg, name, level, label, value])
    valued: dict[str, set[str]] = {r[4]: set() for r in out}
    for r in out:
        if r[3] == "local_authority" and r[5] != "":
            valued[r[4]].add(r[0])
    mhclg.check_period_values(valued, minimum=MIN_YEAR_VALUES, where=where)
    return out


def find_header(rows: list[list], sheet: str) -> int:
    """Index of the header row: the first of the first six rows whose column A is `DCLG code`."""
    for i, row in enumerate(rows[:6]):
        if row and mhclg.heading(row[0]) == "dclg code":
            return i
    raise ValueError(f"{sheet}: no 'DCLG code' heading in the first 6 rows; the layout has moved")


def read_123_sheet(rows: list[list], sheet: str) -> list[list[str]]:
    """Long rows [code, name, level, financial year, component, value] from one year sheet of table 123."""
    year = sheet_year(sheet)
    if year is None:
        raise ValueError(f"{sheet}: not a year sheet")
    title = mhclg.heading(rows[0][0]) if rows and rows[0] else ""
    match = _TITLE_123.fullmatch(title)
    if not match or match.group(1) != sheet:
        raise ValueError(f"{sheet}: expected the title of table 123 for {sheet} at A1, found {sheets.clean(rows[0][0])!r}")
    hi = find_header(rows, sheet)
    for col, text in enumerate(IDENTIFIERS_123):
        mhclg.expect_heading(rows, hi, col, text, where=sheet)
    header = [mhclg.heading(c) for c in rows[hi]]
    columns: dict[int, str] = {}
    first_seen: dict[str, int] = {}
    block = None
    for col in range(len(IDENTIFIERS_123), len(header)):
        if not header[col]:
            continue
        shown = sheets.clean(rows[hi][col])
        if header[col] in MAIN_COMPONENTS:
            name = block = MAIN_COMPONENTS[header[col]]
        else:
            name = SPLIT_COMPONENTS.get((block, header[col]))
            if name is None:
                under = f" under {block!r}" if block else " before any main flow"
                raise ValueError(f"{sheet}: no component name for the heading {shown!r} at {sheets.cell_ref(hi, col)}{under}; "
                                 f"add it to MAIN_COMPONENTS or SPLIT_COMPONENTS")
        if name in first_seen:
            raise ValueError(f"{sheet}: component {name!r} twice, in columns {sheets.column_letters(first_seen[name])} and "
                             f"{sheets.column_letters(col)}")
        first_seen[name] = col
        columns[col] = name
    ids = set(range(len(IDENTIFIERS_123)))
    out: list[list[str]] = []
    valued: dict[str, set[str]] = {flow: set() for flow in MAIN_FLOWS}
    for number, raw in enumerate(rows[hi + 1:], start=hi + 2):
        cells = [sheets.clean(c) for c in raw]
        if not any(cells):
            continue
        _check_value(raw, header, ids, number, sheet)
        code, name = (cells + [""] * 4)[2], (cells + [""] * 4)[3]
        if not name:
            raise ValueError(f"{sheet} row {number}: a row has no authority name (code {code!r})")
        level = mhclg.area_level(code, name)
        for col, component in columns.items():
            value = cells[col] if col < len(cells) else ""
            out.append([code, cells[0], name, level, sheet, component, value])
            if value != "" and level == "local_authority" and component in valued:
                valued[component].add(code)
    if not out:
        raise ValueError(f"{sheet}: no data rows below the header")
    mhclg.check_period_values(valued, minimum=MIN_YEAR_VALUES, where=sheet)
    return out


def _cover_end(rows: list[list], *, table: str, newest: str, contains: bool) -> None:
    """The cover names the table and its span ends where the data ends."""
    if contains:
        text = mhclg.expect_contains(rows, 0, 0, table, where="Cover")
    else:
        sheets.expect_prefix(rows, 0, 0, table, where="Cover")
        text = sheets.clean(rows[0][0])
    span = _SPAN.search(text)
    if not span:
        raise ValueError(f"Cover: the title {text!r} does not end in a span of years")
    if span.group(2) != newest:
        raise ValueError(f"Cover: the title says the table runs to {span.group(2)} but the newest year in the data is {newest}")


def read_table_122(path: Path) -> list[list[str]]:
    book = sheets.read_workbook(path)
    if SHEET_122 not in book:
        raise ValueError(f"{Path(path).name} has no sheet {SHEET_122!r}; it has {list(book)}")
    rows = read_122(book[SHEET_122])
    check_rows_122(rows)
    check_years(rows, first=FIRST_YEAR_122, where=SHEET_122)
    if "Cover" not in book:
        raise ValueError(f"{Path(path).name} has no sheet 'Cover'; it has {list(book)}")
    _cover_end(book["Cover"], table=TITLE_122, newest=_newest(rows), contains=False)
    return rows


def read_table_123(path: Path) -> list[list[str]]:
    book = sheets.read_workbook(path)
    rows: list[list[str]] = []
    for name, sheet_rows in book.items():
        if sheet_year(name) is None:
            continue
        rows.extend(read_123_sheet(sheet_rows, name))
    if not rows:
        raise ValueError(f"{Path(path).name} has no year sheets; it has {list(book)}")
    check_rows_123(rows)
    check_years(rows, first=FIRST_YEAR_123, where="table 123")
    check_england_adds_up(rows)
    if "Cover" not in book:
        raise ValueError(f"{Path(path).name} has no sheet 'Cover'; it has {list(book)}")
    _cover_end(book["Cover"], table="Table 123:", newest=_newest(rows), contains=True)
    return rows


def check_england_adds_up(rows: list[list[str]]) -> None:
    """For each year, England's main flows must add up to its `net_additions` within one dwelling.

    new build + net conversions + net change of use + net other gains and losses - demolitions (+ the Census 2021
    adjustment in the years that have it) = net additions. Raises naming the year and both numbers.
    """
    for year in sorted({r[4] for r in rows}, key=mhclg.year_start):
        england = {r[5]: r[6] for r in rows if r[4] == year and r[3] == "england"}
        if not england:
            raise ValueError(f"{year}: no England row in table 123, so the flows cannot be checked against net additions")
        try:
            figures = {c: float(england[c]) for c in MAIN_FLOWS}
        except (KeyError, ValueError):
            raise ValueError(f"{year}: England has no number for every main flow in table 123") from None
        total = (figures["new_build_completions"] + figures["net_conversions"] + figures["net_change_of_use"]
                 + figures["net_other_gains_and_losses"] - figures["demolitions"]
                 + float(england.get("adjustment_to_census_2021") or 0))
        if abs(total - figures["net_additions"]) > SUM_TOLERANCE:
            raise ValueError(f"{year}: the main flows for England add up to {total:g} but net_additions is {figures['net_additions']:g}")


def _newest(rows: list[list[str]]) -> str:
    return max((r[4] for r in rows), key=mhclg.year_start)


def _files() -> tuple[govuk.Attachment, govuk.Attachment]:
    items = govuk.attachments(LANDING)
    return (govuk.find_attachment(items, title_startswith=TITLE_122),
            govuk.find_attachment(items, title_startswith=TITLE_123))


def edition() -> str:
    _files()
    return govuk.updated_at(LANDING)


def convert(file_122: Path, file_123: Path, target_122: Path, target_123: Path, *, today: date | None = None) -> tuple[Path, Path]:
    """Read both workbooks, check them and write one CSV each, with a header row."""
    net = read_table_122(file_122)
    components = read_table_123(file_123)
    newest_122, newest_123 = _newest(net), _newest(components)
    if newest_122 != newest_123:
        raise ValueError(f"table 122 ends in {newest_122} but table 123 ends in {newest_123}; the two files are from different releases")
    check_current(mhclg.year_start(newest_122), today or _today())
    return (sheets.write_csv([HEADER_122, *net], target_122), sheets.write_csv([HEADER_123, *components], target_123))


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    attachment_122, attachment_123 = _files()
    file_122 = http.download(attachment_122.url, workdir / "122.ods")
    file_123 = http.download(attachment_123.url, workdir / "123.ods")
    target_122, target_123 = convert(file_122, file_123, workdir / "net_additional_dwellings.csv",
                                     workdir / "net_additional_dwellings_components.csv")
    return {TABLE_122: replace_table(client, TABLE_122, target_122, SCHEMA_122, skip_leading_rows=1),
            TABLE_123: replace_table(client, TABLE_123, target_123, SCHEMA_123, skip_leading_rows=1)}
