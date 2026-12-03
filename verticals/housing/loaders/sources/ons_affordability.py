"""ONS house price to workplace-based earnings ratio: local authorities, countries and regions.

One workbook, overwritten each March (single edition `current`; old files move to `previous`), found
through the ONS JSON pages (see `loaders.sources.ons`). Twelve sheets are loaded, wide by year, each
with a title in row 1, the header in row 2 and data from row 3. Each holds one measure. Sheets `5` and
`6` are local authority districts (318 areas) and sheets `1` and `2` are countries and regions
(England and Wales, England, Wales and the nine English regions). Odd numbers are the median and
even numbers the lower quartile:

- `5a` and `1a` `median_price`: median house price in pounds, header `Year ending Sep 1997` and so on.
- `5b` and `1b` `median_earnings`: median gross annual workplace-based earnings in pounds, header `1997`.
- `5c` and `1c` `median_ratio`: median price divided by median earnings, header `1997`.
- `6a` and `2a` `lower_quartile_price`, `6b` and `2b` `lower_quartile_earnings`, `6c` and `2c`
  `lower_quartile_ratio`: the same three for the lower quartile.

Both groups use the same wording for price year (year ending September), earnings year and ratio, so
they sit in one table and a regional or England figure can be shown beside each authority. County
sheets (`3` and `4`) are not loaded. The local authority sheets have four id columns (`Country/Region
code`, `Country/Region name`, `Local authority code`, `Local authority name`) and the raw table keeps
the last two; the country and region sheets have `Code` and `Name`. Each `c` sheet ends with a
`5-Year Average` column, which is not a year and is left out.

`year` is the four digit year as the publisher labels it. On the price sheets the label is
`Year ending Sep 2025`, so the year is the one the twelve months to September end in; on the earnings
sheets it is the survey year (April of that year). The ratio sheets use the plain year. A later dbt
model records the September end. `basis` is always `workplace`. Codes are on current boundaries
across the whole back series. Missing values (`[x]`) become empty, never zero; the whole table is
replaced on every load. The latest year's earnings are provisional.

Each sheet's title is checked against what is expected for its number, so a re-ordered workbook fails
naming the sheet and cell. Other guards: every area appears on all sheets of its group, each local
authority sheet holds at least 300 authority rows, years run from 1997 without a gap and the newest
is not older than the year before the release, no repeated (area code, area name, measure, year),
values must be plain numbers, and a value outside the table's columns raises.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import http, ons

DATASET = "/peoplepopulationandcommunity/housing/datasets/ratioofhousepricetoworkplacebasedearningslowerquartileandmedian"
TABLE = "ons_affordability"
FIRST_YEAR = 1997
MIN_AUTHORITIES = 300
AUTHORITY_CODE = r"E0[6-9]\d{6}|W06\d{6}"


class Sheet(NamedTuple):
    measure: str
    title: str  # the start of the sheet's title, before the span of years
    level: str  # "authority" or "region"


def _sheets() -> dict[str, Sheet]:
    kinds = [("a", "price", "{q} house price"), ("b", "earnings", "{q} gross annual workplace-based earnings"),
             ("c", "ratio", "Ratio of {l} house price to {l} gross annual workplace-based earnings")]
    out = {}
    for number, quartile, level, where in [("1", "median", "region", "by country and region"), ("2", "lower_quartile", "region", "by country and region"),
                                           ("5", "median", "authority", "by local authority district"), ("6", "lower_quartile", "authority", "by local authority district")]:
        word = "Median" if quartile == "median" else "Lower quartile"
        for letter, measure, pattern in kinds:
            text = pattern.format(q=word, l=word.lower())
            out[f"{number}{letter}"] = Sheet(f"{quartile}_{measure}", f"Table {number}{letter} - {text} {where}", level)
    return dict(sorted(out.items()))


SHEETS = _sheets()
MEASURES = [s.measure for s in SHEETS.values() if s.level == "authority"]
HEADERS = {
    "authority": ["Country/Region code", "Country/Region name", "Local authority code", "Local authority name"],
    "region": ["Code", "Name"],
}
YEAR = r"(?:Year ending Sep )?\d{4}"
HEADER = ["area_code", "area_name", "measure", "basis", "year", "value"]
SCHEMA = [(c, "FLOAT64" if c == "value" else "STRING") for c in HEADER]


def edition() -> str:
    """The date of the newest release, from the ONS landing page."""
    return ons.release_date(DATASET)


def read_sheet(rows: list[list], sheet: str, spec: Sheet) -> list[list[str]]:
    """Long rows [area code, area name, measure, basis, year, value] for one sheet."""
    ids = HEADERS[spec.level]
    id_cols = list(range(len(ids)))
    sheets.expect_prefix(rows, 0, 0, spec.title, where=sheet)
    for col, text in enumerate(ids):
        sheets.expect(rows, 1, col, text, where=sheet)
    header = [sheets.clean(c) for c in rows[1]]
    for number, raw in enumerate(rows[2:], start=3):
        for col, cell in enumerate(raw):
            text = sheets.clean(cell)
            if not text or col < len(ids):
                continue
            if col >= len(header) or not header[col]:
                raise ValueError(f"{sheet} row {number}: a value in column {sheets.column_letters(col)} that has no header; the layout has moved")
            checks.number(text, where=f"{sheet} {sheets.cell_ref(number - 1, col)}")
    try:
        long = list(sheets.unpivot(rows, header_row=1, id_cols=id_cols, value_name="value", period_name="year",
                                   period=YEAR, ignore=["5-Year Average"] if sheet.endswith("c") else []))
    except ValueError as error:
        raise ValueError(f"{sheet}: {error}") from None
    out = []
    for *keys, label, value in long:
        code, name = keys[-2], keys[-1]
        if not code or not name:
            raise ValueError(f"{sheet}: a row has no area code or name ({code!r}, {name!r})")
        out.append([code, name, spec.measure, "workplace", label[-4:], value])
    if spec.level == "authority":
        checks.check_minimum({r[0] for r in out}, AUTHORITY_CODE, minimum=MIN_AUTHORITIES, where=sheet, what="local authority")
    return out


def check_areas(by_sheet: dict[str, list[list[str]]]) -> None:
    """Raise if sheets of one group (authorities, or countries and regions) do not list the same (code, name) areas."""
    first: dict[str, tuple[str, set]] = {}
    for sheet, rows in by_sheet.items():
        areas = {(r[0], r[1]) for r in rows}
        level = SHEETS[sheet].level
        if level not in first:
            first[level] = (sheet, areas)
        elif areas != first[level][1]:
            diff = sorted(areas ^ first[level][1])[:3]
            raise ValueError(f"{sheet} and {first[level][0]} list different areas, for example {diff}")


def check_years(rows: list[list[str]], *, released: str | None = None) -> None:
    """Years must start in 1997 and have no gap; with `released`, the newest must be no older than the year before it."""
    floor = int(released[:4]) - 1 if released is not None else None
    checks.check_periods([int(r[4]) for r in rows], noun="year", show=str, first=FIRST_YEAR,
                         newest_floor=floor, release=released, tolerance="a year")


def convert(workbook: Path, target: Path, *, released: str | None = None) -> Path:
    """Write the twelve sheets, unpivoted and stacked, as a CSV with a header row.

    With `released` (the release date), also check the newest year is not stale.
    """
    by_sheet = {}
    for sheet, spec in SHEETS.items():
        by_sheet[sheet] = read_sheet(sheets.read_sheet(workbook, sheet), sheet, spec)
        if not by_sheet[sheet]:
            raise ValueError(f"{sheet}: no data rows below the header")
    check_areas(by_sheet)
    rows = [r for sheet_rows in by_sheet.values() for r in sheet_rows]
    checks.check_unique(rows, key=[0, 1, 2, 4], label="area code, area name, measure, year")
    years = {sheet: {r[4] for r in rs} for sheet, rs in by_sheet.items()}
    if len({frozenset(y) for y in years.values()}) != 1:
        raise ValueError("the sheets do not cover the same years")
    check_years(rows, released=released)
    return sheets.write_csv([HEADER, *rows], target)


def load(client, workdir: Path) -> dict[str, int]:
    released = ons.release_date(DATASET)
    workbook = http.download(ons.current_file_url(DATASET), workdir / "ons_affordability.xlsx")
    csv_file = convert(workbook, workdir / "ons_affordability.csv", released=released)
    return {TABLE: replace_table(client, TABLE, csv_file, SCHEMA, skip_leading_rows=1)}
