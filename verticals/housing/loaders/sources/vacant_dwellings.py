"""Ministry of Housing, Communities and Local Government empty homes, by local authority in England.

Live table 615, "Vacant dwellings by local authority district: England, from 2004", an OpenDocument workbook on the gov.uk
page `government/statistical-data-sets/live-tables-on-dwelling-stock-including-vacants`, found through the gov.uk content
API (see `govuk.py`) by the start of the attachment title ("Table 615:"). Read with calamine (`sheets.read_sheet`).

Two sheets are loaded, both wide by the date councils counted their empty homes for council tax (the first Monday in
October since 2013; 1 November in 2004), one column per year `01/11/2004` ... `05/10/2026`:

  `All_vacants`             every empty home on the council tax list, short and long term
  `All_long_term_vacants`   homes empty and substantially unfurnished for more than six months

The other sheets (empty homes owned by councils or housing associations, and a discontinued public sector sheet) are
not loaded. Header row 3 (`Geography type`, `ONS code`, `Area`), data from row 4: England, the nine regions and every
local authority that existed at some point since 2004 under the code it had then. `Geography type` (`Country`,
`Region`, `Non-metropolitan district` ...) leads each row since the October 2026 count was added; it is not loaded,
the level comes from the code (`mhclg.area_level`). `[x]` (the authority did not exist that year) becomes an empty
value.

Raw columns: `area_code, area_name, area_level, count_date, measure, value`, one row per area, count date and measure
(`all_vacant` or `long_term_vacant`). Abolished authorities keep their old code; the models roll them forward.

Edition: the gov.uk page's update time.

Guards: the title and header cells, a date in every year column without a gap from 2004, a number or `[x]` in every
cell, every code known to `mhclg.area_level`, at least `MIN_YEAR_VALUES` local authorities with a figure each year,
long-term empty homes never more than all empty homes, the authorities adding up to England, and a newest count no
older than the calendar allows (`check_current`).

Licence: Open Government Licence v3.0.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import govuk, http, mhclg

LANDING = "government/statistical-data-sets/live-tables-on-dwelling-stock-including-vacants"
TITLE = "Table 615:"
TABLE = "vacant_dwellings"
HEADER = ["area_code", "area_name", "area_level", "count_date", "measure", "value"]
SCHEMA = [(c, "INT64" if c == "value" else "DATE" if c == "count_date" else "STRING") for c in HEADER]

# sheet name -> (measure, start of the title in cell A1)
SHEETS = {
    "All_vacants": ("all_vacant", "All vacants: All vacant dwellings by local authority district, England, from 2004"),
    "All_long_term_vacants": ("long_term_vacant",
                              "All long-term vacants: All long-term vacant dwellings by local authority district, England, from 2004"),
}
HEADER_ROW = 2
# The columns before the first year: geography type, ONS code, area.
LEAD = ["Geography type", "ONS code", "Area"]
_CODE, _NAME = LEAD.index("ONS code"), LEAD.index("Area")
FIRST_YEAR = 2004
# Local authorities with a figure in every year. 354 before the 2009 changes and 296 in 2025; the floor sits under that.
MIN_YEAR_VALUES = 290
# The authorities are rounded in no year, but England in 2012 carries a fraction (an imputed authority), so the sum
# may sit a little under or over the published England figure.
SUM_TOLERANCE = 5
_DATE = re.compile(r"([0-9]{2})/([0-9]{2})/([0-9]{4})")


def _today() -> date:
    return date.today()


def parse_date(text: str, *, where: str) -> date:
    """`06/10/2025` (day/month/year) as a date."""
    match = _DATE.fullmatch(text)
    if not match:
        raise ValueError(f"{where}: year column {text!r} is not a count date like 06/10/2025")
    day, month, year = (int(g) for g in match.groups())
    return date(year, month, day)


def check_current(newest: date, today: date) -> None:
    """Raise if the newest count is behind what the ministry has published.

    Councils count empty homes in October and the ministry publishes them with the council tax base the next spring,
    so from 1 July a year the newest count must be the October before it.
    """
    required = today.year - 1 if today >= date(today.year, 7, 1) else today.year - 2
    if newest.year < required:
        raise ValueError(f"the newest count is {newest.isoformat()}, but by {today.isoformat()} the ministry has published the "
                         f"October {required} count; a late publisher fails the load until the table appears")


def read_vacants(rows: list[list], sheet: str) -> list[list]:
    """Long rows [code, name, level, count date, measure, value] from one sheet."""
    measure, title = SHEETS[sheet]
    sheets.expect_prefix(rows, 0, 0, title, where=sheet)
    for col, heading in enumerate(LEAD):
        sheets.expect(rows, HEADER_ROW, col, heading, where=sheet)
    header = [sheets.clean(c) for c in rows[HEADER_ROW]]
    dates = {i: parse_date(h, where=sheet) for i, h in enumerate(header) if i >= len(LEAD) and h}
    checks.check_periods(sorted(d.year for d in dates.values()), noun="year", show=str, first=FIRST_YEAR)
    out = []
    for number, raw in enumerate(rows[HEADER_ROW + 1:], start=HEADER_ROW + 2):
        cells = [sheets.clean(c) for c in raw]
        if not any(cells):
            continue
        code, name = cells[_CODE], cells[_NAME]
        if not name:
            raise ValueError(f"{sheet} row {number}: no area name (code {code!r})")
        level = mhclg.area_level(code, name)
        for col, cell in enumerate(cells[len(LEAD):], start=len(LEAD)):
            if col not in dates:
                if cell:
                    raise ValueError(f"{sheet} {sheets.cell_ref(number - 1, col)}: a value under no year heading; the layout has moved")
                continue
            if cell:
                value = float(checks.number(cell, where=f"{sheet} {sheets.cell_ref(number - 1, col)}"))
                cell = str(round(value))
            out.append([code, name, level, dates[col].isoformat(), measure, cell])
    if not out:
        raise ValueError(f"{sheet}: no data rows below the header")
    valued: dict[str, set[str]] = {}
    for r in out:
        valued.setdefault(r[3], set())
        if r[2] == "local_authority" and r[5] != "":
            valued[r[3]].add(r[0])
    mhclg.check_period_values(valued, minimum=MIN_YEAR_VALUES, where=sheet)
    return out


def check_long_term_within_all(rows: list[list]) -> None:
    """Long-term empty homes are a part of all empty homes, so never more, for any area and year."""
    values = {(r[0], r[1], r[3], r[4]): int(r[5]) for r in rows if r[5] != ""}
    for (code, name, when, measure), value in values.items():
        if measure != "long_term_vacant":
            continue
        total = values.get((code, name, when, "all_vacant"))
        if total is not None and value > total:
            raise ValueError(f"{name} {when}: {value} long-term empty homes but only {total} empty homes in all")


def check_england_adds_up(rows: list[list]) -> None:
    """The local authorities of each count add up to England, within rounding."""
    england: dict[tuple[str, str], int] = {}
    authorities: dict[tuple[str, str], int] = {}
    for r in rows:
        if r[5] == "":
            continue
        key = (r[3], r[4])
        if r[2] == "england":
            england[key] = int(r[5])
        elif r[2] == "local_authority":
            authorities[key] = authorities.get(key, 0) + int(r[5])
    for key, total in sorted(england.items()):
        if abs(authorities.get(key, 0) - total) > SUM_TOLERANCE:
            raise ValueError(f"{key[1]} {key[0]}: the local authorities add up to {authorities.get(key, 0)}, England is {total}")


def read_table(path: Path, *, today: date | None = None) -> list[list]:
    rows = []
    for sheet in SHEETS:
        rows += read_vacants(sheets.read_sheet(path, sheet), sheet)
    checks.check_unique(rows, key=[0, 1, 3, 4], label="area code, area name, count date, measure")
    check_long_term_within_all(rows)
    check_england_adds_up(rows)
    check_current(max(date.fromisoformat(r[3]) for r in rows), today or _today())
    return rows


def _file() -> govuk.Attachment:
    return govuk.find_attachment(govuk.attachments(LANDING), title_startswith=TITLE)


def edition() -> str:
    _file()
    return govuk.updated_at(LANDING)


def convert(file: Path, target: Path, *, today: date | None = None) -> Path:
    return sheets.write_csv([HEADER, *read_table(file, today=today)], target)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    file = http.download(_file().url, workdir / "615.ods")
    target = convert(file, workdir / f"{TABLE}.csv")
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
