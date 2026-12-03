"""Ministry of Housing, Communities and Local Government council tax levels set by local authorities in England.

Two OpenDocument workbooks on the gov.uk page `government/statistical-data-sets/live-tables-on-council-tax`, found through
the gov.uk content API (see `govuk.py`) by the start of the attachment title (the Band D title gained "(revised)" and the
file names carry the year):

  "Band D Council Tax figures 1993 onwards"        Band_D_2026-27.ods
  "Average Council Tax per dwelling 1993 onwards"  CT_per_dwelling_2026-27.ods

pandas' OpenDocument reader fails on both (spreadsheet errors in a helper sheet), so they are read with calamine through
`sheets.read_sheet`. Four data sheets are loaded. Each has the title in row 1, a sentence in row 2, the header in row 3 and
data from row 4, wide by financial year (`1993 to 1994` ... `2026 to 2027`) with a final `Notes` column that is not loaded.

Measures: `measure` names which published table and column the number comes from. All are pounds per year in England.

  band_d_area              workbook Band_D, sheet `Area_CT` (Table 5: Band D area council tax). The Band D bill for the
                           whole area including every precept (district or unitary, county, police, fire, Greater London
                           Authority, combined authority and parish). This is the figure a household pays and the one to
                           use for comparing places. The published England row is the average Band D in England.
  band_d_including_parish  workbook Band_D, sheet `inc_PP` (Table 1). The Band D of the one authority's own element
                           including parish precepts. For a district, unitary or borough it is that council's own charge
                           only; counties, police, fire and combined authorities appear on their own rows with their own
                           precept. These do not add to the area bill by row, so use `band_d_area` for a household bill.
  band_d_excluding_parish  workbook Band_D, sheet `exc_PP` (Table 3). The same element without parish precepts. Starts in
                           1996-97, the first year the publisher has it.
  average_per_dwelling     workbook CT_per_dwelling, sheet `Average_Per_Dwelling`. Total council tax payable in the area
                           divided by the number of chargeable dwellings (Bands A to H counted equally), not Band D.

The percentage sheets (`inc_PP_(%)`, `exc_PP_(%)`, `Area_CT_(%)`) and the interactive `Live_Table`, `Summary` and `list`
sheets are not loaded.

Raw columns: `area_code, area_name, area_level, measure, financial_year, value`.

  area_code      the ONS code from the sheet's `ONS Code` column. Abolished authorities carry `[z]` there, which is loaded
                 as an empty code and the name is kept. The England row has `TE` on `Average_Per_Dwelling` (kept as
                 published) and `[z]` (empty) on `Area_CT`, so England is found by `area_level` = `england`, not by code.
                 The publisher's own authority code (`Code`, for example `E3831`) is not loaded.
  area_name      the `Authority` column, trimmed.
  area_level     derived from the sheet's `Class` column, with the sheet's own codes as follows:
                   local_authority            SD shire district, UA unitary, MD metropolitan district, OLB outer London
                                              borough, ILB inner London borough
                   county                     SC shire county council
                   police                     PCC police and crime commissioner, MP metropolitan police, SP shire police
                   fire                       CFA combined fire authority, MF metropolitan fire and rescue authority
                   combined_authority         CA
                   greater_london_authority   GLA
                   england                    Eng or TE, the national row
                   aggregate                  the group rows at the top of `Area_CT` (they have no region and carry a
                                              group label for a code, such as `ILB ex GLA` or `Eng excl`): totals and
                                              averages of other rows. Leave them out of any sum
                   (empty)                    class `-`: one old district row on `Average_Per_Dwelling` (Medina) that
                                              the sheet gives no class for. It is left unclassified, not guessed.
                 Sums over `local_authority` rows count every authority once for each year it existed, so a reorganised
                 council appears as an old (abolished) row and a new one; filter on a non-empty value to use a year.
  measure        one of the four names above.
  financial_year `2026-27` form, from the header `2026 to 2027`.
  value          the number as published. Cells holding `[z]` (not applicable: an authority did not exist in that year)
                 and `[x]` (not available) are empty, never zero. The rows stay so a gap is visible. A genuine `0` (a
                 combined authority with no precept) is kept as 0. `[r]` revision markers in the Notes column are not values.

Edition label: the financial year in the file names plus the date the gov.uk page was last updated (the page also carries
unrelated parish tables, so the label changes harmlessly when those are added).

Guards: the two file names must name the same financial year, and it must be the current financial year from 1 April
(the ministry publishes each year in March, before the year starts, so a workbook still ending in last year after 1 April
is stale); every year column of every series must give numbers for at least 290 local authority codes (the real files give
296 in every year, so a blank or truncated column stops the load); a row with no Region on `Area_CT` is a group row only if
its codes are not those of a local authority, otherwise the load stops; class `-` is accepted only for Medina on
`Average_Per_Dwelling`; every title
and header cell is checked by position and a new or renamed column stops the load; every header after the identifiers must
be a financial year of two consecutive years; a value must be a plain number and no cell may sit under a blank header or
beyond the header; `Current` must be YES or NO and `Class` a known code; each series must start in its own first year
(1993-94, or 1996-97 for excluding parish) and run without a gap, and its newest year must be the one in the file name;
every sheet must hold at least 300 local authority codes; no repeated (area code, area name, measure, year). Nothing is
replaced until both workbooks have been read and checked.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import NamedTuple

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import govuk, http, mhclg

LANDING = "government/statistical-data-sets/live-tables-on-council-tax"
BAND_D_TITLE = "Band D Council Tax figures"
PER_DWELLING_TITLE = "Average Council Tax per dwelling"
TABLE = "council_tax_levels"

HEADER = ["area_code", "area_name", "area_level", "measure", "financial_year", "value"]
SCHEMA = [(c, "FLOAT64" if c == "value" else "STRING") for c in HEADER]
MIN_AUTHORITIES = 300
# Local authority codes that must carry a number in every year column. The real files show 296 in every year of every
# series (the current number of billing authorities; early years have more rows but many are abolished authorities with
# no code), so the floor sits just under that.
MIN_YEAR_VALUES = 290
AUTHORITY_CODE = mhclg.AUTHORITY_CODE
PERIOD = r"[0-9]{4} to [0-9]{4}"
IDENTIFIERS = ["Code", "ONS Code", "Authority", "Current", "Class"]


class Sheet(NamedTuple):
    measure: str
    workbook: str  # "band_d" or "per_dwelling"
    sheet: str
    title: str  # start of the title in A1, before the span of years
    header: list[str]  # identifier columns, left to right
    first_year: int  # start year of the first financial year


SHEETS = [
    Sheet("band_d_area", "band_d", "Area_CT", "Table 5: Band D area council tax for local authorities from",
          IDENTIFIERS + ["Region"], 1993),
    Sheet("band_d_including_parish", "band_d", "inc_PP",
          "Table 1: Band D council tax for local authorities including parish precepts from", IDENTIFIERS, 1993),
    Sheet("band_d_excluding_parish", "band_d", "exc_PP",
          "Table 3: Band D council tax for local authorities excluding parish precepts from", IDENTIFIERS, 1996),
    Sheet("average_per_dwelling", "per_dwelling", "Average_Per_Dwelling", "Average council tax per dwelling from",
          IDENTIFIERS, 1993),
]

LEVELS = {
    "SD": "local_authority", "UA": "local_authority", "MD": "local_authority", "OLB": "local_authority",
    "ILB": "local_authority", "SC": "county", "PCC": "police", "MP": "police", "SP": "police", "CFA": "fire",
    "MF": "fire", "CA": "combined_authority", "GLA": "greater_london_authority", "Eng": "england",
    "TE": "england",
}
# Class `-` is accepted only where the real file has it: Medina on Average_Per_Dwelling (an old Isle of Wight district)
UNCLASSIFIED = {("Average_Per_Dwelling", "Medina")}
_AUTHORITY_ROW_CODE = re.compile(r"E[0-9]{4}[a-z]?")
# Classes that only the group rows at the top of Area_CT use besides the ones above
GROUP_CLASSES = {"LB", ""}
CURRENT = {"YES", "NO"}
_YEAR_IN_NAME = re.compile(r"([0-9]{4})-([0-9]{2})\.ods$")


def _today() -> date:
    return date.today()


financial_year = mhclg.financial_year
_show = mhclg.show_year


def year_from_name(filename: str) -> str:
    """The financial year (like 2026-27) at the end of a file name; raises if it is not two consecutive years."""
    match = _YEAR_IN_NAME.search(filename)
    if not match:
        raise LookupError(f"no financial year in the file name {filename!r}")
    start, end = int(match.group(1)), int(match.group(2))
    if end != (start + 1) % 100:
        raise ValueError(f"{filename}: {match.group(1)}-{match.group(2)} is not two consecutive years")
    return f"{start}-{match.group(2)}"


def check_current(year: str, today: date) -> None:
    """Raise if `year` (like 2026-27) is not the current financial year once that year's workbooks are out.

    The ministry publishes each year's levels in March, before the financial year starts on 1 April, so from 1 April
    the newest year in the workbook must be the financial year `today` falls in. Before 1 April, last year's is fine.
    """
    this = today.year if today.month >= 4 else today.year - 1
    if int(year[:4]) < this:
        raise ValueError(f"the newest workbooks are for {year}, but the financial year of {today.isoformat()} is {_show(this)} "
                         f"and its workbooks are published in March")


def _files() -> tuple[govuk.Attachment, govuk.Attachment, str]:
    items = govuk.attachments(LANDING)
    band_d = govuk.find_attachment(items, title_startswith=BAND_D_TITLE)
    per_dwelling = govuk.find_attachment(items, title_startswith=PER_DWELLING_TITLE)
    a, b = year_from_name(band_d.filename), year_from_name(per_dwelling.filename)
    if a != b:
        raise ValueError(f"the two files name different years: {band_d.filename} is {a}, {per_dwelling.filename} is {b}")
    return band_d, per_dwelling, a


def edition() -> str:
    *_, year = _files()
    return f"{year}, {govuk.updated_at(LANDING)}"


def area_level(spec: Sheet, name: str, cls: str, region: str | None, codes: tuple[str, str] = ("", "")) -> str:
    """The area level for one row; raises on a class this loader has not met.

    Group rows (Area_CT rows with no Region) are recognised positively: a blank Region on a row whose own or ONS code has
    the shape of a local authority's is a real authority with a missing region, not a group, and raises.
    """
    group = region == ""  # only Area_CT has a Region column, and only its group rows leave it blank
    if group:
        own, ons = codes
        if _AUTHORITY_ROW_CODE.fullmatch(own) or re.fullmatch(AUTHORITY_CODE, ons):
            raise ValueError(f"{spec.sheet}: {name!r} (code {own!r}, ONS code {ons!r}) has no Region but a local authority code; "
                             f"it would be dropped from every local authority sum")
    if cls in ("Eng", "TE"):
        return "england"
    if group:
        if cls not in LEVELS and cls not in GROUP_CLASSES:
            raise ValueError(f"{spec.sheet}: unknown class {cls!r} on {name!r}")
        return "greater_london_authority" if cls == "GLA" else "aggregate"
    if cls == "-" and (spec.sheet, name) in UNCLASSIFIED:
        return ""
    if cls not in LEVELS:
        raise ValueError(f"{spec.sheet}: unknown class {cls!r} on {name!r}")
    return LEVELS[cls]


def read_sheet(rows: list[list], spec: Sheet) -> list[list[str]]:
    """Long rows [area code, area name, area level, measure, financial year, value] for one sheet."""
    where = spec.sheet
    sheets.expect_prefix(rows, 0, 0, spec.title, where=where)
    for col, text in enumerate(spec.header):
        sheets.expect(rows, 2, col, text, where=where)
    header = [sheets.clean(c) for c in rows[2]]
    id_cols = list(range(len(spec.header)))
    for number, raw in enumerate(rows[3:], start=4):
        for col, cell in enumerate(raw):
            text = sheets.clean(cell)
            if not text or col in id_cols or (col < len(header) and header[col] == "Notes"):
                continue
            if col >= len(header) or not header[col]:
                raise ValueError(f"{where} row {number}: a value in column {sheets.column_letters(col)} that has no header; the layout has moved")
            checks.number(text, where=f"{where} {sheets.cell_ref(number - 1, col)}")
    try:
        long = list(sheets.unpivot(rows, header_row=2, id_cols=id_cols, value_name="value", period_name="financial year",
                                   period=PERIOD, ignore=["Notes"]))
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None
    if not long:
        raise ValueError(f"{where}: no data rows below the header")

    region_at = spec.header.index("Region") if "Region" in spec.header else None
    out = []
    for ids, label, value in ((r[:-2], r[-2], r[-1]) for r in long):
        code, name, current, cls = ids[1], ids[2], ids[3], ids[4]
        if not name:
            raise ValueError(f"{where}: a row has no authority name (code {code!r})")
        if current not in CURRENT:
            raise ValueError(f"{where}: Current is {current!r} on {name!r}, expected YES or NO")
        level = area_level(spec, name, cls, ids[region_at] if region_at is not None else None, (ids[0], code))
        try:
            year = financial_year(label)
        except ValueError as error:
            raise ValueError(f"{where}: {error}") from None
        out.append([code, name, level, spec.measure, year, value])
    checks.check_minimum({r[0] for r in out if r[2] == "local_authority"}, AUTHORITY_CODE, minimum=MIN_AUTHORITIES,
                         where=where, what="local authority")
    # Every year column must carry numbers: a blank column keeps its header and would otherwise load as all empty.
    valued: dict[str, set[str]] = {r[4]: set() for r in out}
    for r in out:
        if r[2] == "local_authority" and r[5] != "":
            valued[r[4]].add(r[0])
    mhclg.check_period_values(valued, minimum=MIN_YEAR_VALUES, where=f"{where} {spec.measure}")
    return out


def check_rows(rows: list[list[str]], spec: Sheet) -> None:
    checks.check_unique(rows, key=[0, 1, 3, 4], label="area code, area name, measure, financial year")


def check_years(rows: list[list[str]], spec: Sheet, *, newest: str) -> None:
    """Years run from the series' first year without a gap, and the newest is `newest` (the file name's year)."""
    starts = sorted({int(r[4][:4]) for r in rows})
    checks.check_periods(starts, noun="year", show=_show, first=spec.first_year)
    if _show(starts[-1]) != newest:
        raise ValueError(f"{spec.sheet}: the newest year in the data is {_show(starts[-1])}, but the file name says {newest}")


def convert(band_d: Path, per_dwelling: Path, target: Path, *, year: str, today: date | None = None) -> Path:
    """Read the four sheets, check them and write them stacked as a CSV with a header row."""
    check_current(year, today or _today())
    workbooks = {"band_d": band_d, "per_dwelling": per_dwelling}
    stacked: list[list[str]] = []
    for spec in SHEETS:
        rows = read_sheet(sheets.read_sheet(workbooks[spec.workbook], spec.sheet), spec)
        check_rows(rows, spec)
        check_years(rows, spec, newest=year)
        stacked.extend(rows)
    return sheets.write_csv([HEADER, *stacked], target)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    band_d, per_dwelling, year = _files()
    check_current(year, _today())
    band_d_file = http.download(band_d.url, workdir / "band_d.ods")
    per_dwelling_file = http.download(per_dwelling.url, workdir / "ct_per_dwelling.ods")
    target = convert(band_d_file, per_dwelling_file, workdir / "council_tax_levels.csv", year=year)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
