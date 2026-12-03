"""ONS mid-year population estimates: every area of the UK by year, and every 2021 neighbourhood (LSOA) by year.

Two ONS datasets, each found through the ONS JSON pages (see `loaders.sources.ons`), giving two raw tables.

`population_local_authority` comes from "Population estimates for the UK, England, Wales, Scotland and Northern
Ireland". Each year adds three editions (`mid2025`, `mid2011tomid2025`, `ukpopulationestimates1838to2025`) and the
landing page's order is not relied on: the edition is the slug `mid(\\d{4})` with the highest year, and its one
workbook (`mye25tablesuk.xlsx` for mid-2025) is read. Sheet `MYE4` has title and feedback rows 1 to 7, the header on
row 8 (`Code`, `Name`, `Geography`, then `Mid-2025` back to `Mid-2011`, newest first) and one row per area, with no
footer. It is unpivoted to one row per area and year, so a new year column is picked up. The newest column must be
the edition's year and the years must run from 2011 without a gap. Rows are UK, Great Britain, England and Wales,
countries, regions, counties, metropolitan counties and authorities, told apart by `geography`, so sum over one level
only. Names of countries and regions are in capitals as published. Back years are revised (mid-2022 to mid-2024 in
October 2026), so the table is replaced in full.

`population_lsoa` comes from "Lower layer Super Output Area population estimates". The landing page lists 20
editions with irregular slugs; most are superseded files on 2011 neighbourhoods. The editions read are those whose one
download fully matches `sapelsoasyoa(\\d{4})(\\d{4})\\.xlsx` (four on 28 November 2026: 2011 to 2014, 2015 to 2018,
2019 to 2022 and 2022 to 2024, 87 to 117 MB each). Each workbook has front sheets (`Cover sheet`, `Contents`,
`Notes`, `Related publications`) and one sheet per year named `Mid-YYYY LSOA 2021`; the year comes from the sheet
name, the sheet years must be exactly the span in the file name, and the sheet's title in A1 must end `mid-YYYY`. Any
other sheet name holding a digit, `LSOA` or `Mid` raises. Data sheets have three title rows, the header on row 4 and
one row per neighbourhood: `LAD 2021 Code` and `LAD 2021 Name` in the older workbooks, `LAD 2023 Code` and
`LAD 2023 Name` in 2022 to 2024 (any `LAD YYYY` pair is accepted, the year being the authority boundaries'), then
`LSOA 2021 Code`, `LSOA 2021 Name`, `Total`, and single years of age by sex (`F0` to `F90`, `M0` to `M90`). Only the
codes, the neighbourhood name and `Total` are loaded: the publisher advises against direct use of single years of age.
Each year must hold the full 2021 neighbourhood set (33,755 English, 1,917 Welsh), each once, with whole-number totals.
Where a year is in two workbooks (mid-2022 today) the copy from the edition released later wins, and
`edition_released` records which edition each row came from. ONS edition dates are unreliable (edition `mid2014`
is dated 2013-11-26), so the order is cross-checked: the winning workbook must also run to the same or a later year
than the other, by its sheets and file name, or the load raises naming both; two workbooks released the same day
with the same year raise too. Downloaded workbooks are deleted whether or not the load succeeds. Years must run from 2011 without a gap, and the newest year's 30 June must be no more than 24 months before the
landing page's release date, so a new edition whose workbook is not found stops the load instead of leaving old data.

Workbooks are streamed to disk and read one sheet at a time with `python-calamine`: peak memory measured on
28 November 2026 was about 0.8 GB per workbook (1.1 GB holding all four sheets of the largest), so `openpyxl` is not
needed.

The 1 December 2026 edition (`sapelsoasyoa20222025.xlsx`: mid-2025 added, mid-2022 to mid-2024 revised, replacing the
2022 to 2024 workbook) has two authority code columns: `LAD 2025 Code`, `LAD 2023 Code`, `LAD Name`, then
`LSOA 2021 Code`, `LSOA 2021 Name`, `Total` in columns D to F. The two codes differ only for Barnsley and Sheffield
(new 2025 codes). The older boundaries' code is loaded, so all years share 2023 boundaries. The loader stops, naming
the sheet or cell, if a sheet is named differently, its title or header moves, or a year is short of the 2021
neighbourhood set.

Edition label: `<local authority release date>, <neighbourhood release date>` from the two landing pages, for
example `2026-10-01, 2025-11-07`.
"""

from __future__ import annotations

import csv
import re
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from python_calamine import CalamineWorkbook

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import http, ons

LA_DATASET = "/peoplepopulationandcommunity/populationandmigration/populationestimates/datasets/populationestimatesforukenglandandwalesscotlandandnorthernireland"
LSOA_DATASET = "/peoplepopulationandcommunity/populationandmigration/populationestimates/datasets/lowersuperoutputareamidyearpopulationestimates"
LA_SLUG = r"mid(\d{4})"
LSOA_FILE = r"sapelsoasyoa(\d{4})(\d{4})\.xlsx"

LA_TABLE = "population_local_authority"
LSOA_TABLE = "population_lsoa"
LA_SHEET = "MYE4"
LA_HEADER_ROW = 7  # row 8, counted from zero
LSOA_HEADER_ROW = 3  # row 4
FIRST_YEAR = 2011
MAX_AGE_MONTHS = 24
AREAS = checks.LSOA_2021

LA_COLUMNS = ["area_code", "area_name", "geography", "year", "population"]
LA_SCHEMA = [("area_code", "STRING"), ("area_name", "STRING"), ("geography", "STRING"),
             ("year", "INT64"), ("population", "INT64")]
LSOA_COLUMNS = ["lsoa_code", "lsoa_name", "local_authority_code", "year", "population", "edition_released"]
LSOA_SCHEMA = [("lsoa_code", "STRING"), ("lsoa_name", "STRING"), ("local_authority_code", "STRING"),
               ("year", "INT64"), ("population", "INT64"), ("edition_released", "DATE")]

NO_DATA = "No data"  # the population workbooks' missing marker; it becomes empty
_DATA_SHEET = re.compile(r"Mid-(\d{4}) LSOA 2021")
_LOOKS_LIKE_DATA = re.compile(r"\d|lsoa|mid", re.IGNORECASE)
_LAD_CODE = re.compile(r"LAD (\d{4}) Code")
_AREA_CODE = re.compile(r"[A-Z]\d{8}")
_LSOA_CODE = re.compile(r"[EW]01\d{6}")
_LA_CODE = re.compile(r"[EW]\d{8}")


def edition() -> str:
    return f"{ons.release_date(LA_DATASET)}, {ons.release_date(LSOA_DATASET)}"


def newest_allowed_year(released: str) -> int:
    """The oldest mid-year that may be a series' newest for a release on `released` (YYYY-MM-DD).

    Its 30 June must be no more than `MAX_AGE_MONTHS` before the release month.
    """
    months = int(released[:4]) * 12 + int(released[5:7]) - MAX_AGE_MONTHS - 6
    return -(-months // 12)


def _check_years(years, *, released: str | None) -> None:
    checks.check_periods(
        list(years), noun="year", show=str, first=FIRST_YEAR,
        newest_floor=newest_allowed_year(released) if released else None, release=released,
        tolerance=f"{MAX_AGE_MONTHS} months (from 30 June)")


def _population(text: str, *, where: str) -> str:
    """A cleaned population cell as whole-number text; `No data` and blanks become empty; anything else raises."""
    if text == NO_DATA:
        return ""
    if text and not re.fullmatch(r"\d+", text):
        raise ValueError(f"{where}: {text!r} is not a whole number")
    return text


# Local authorities


def local_authority_file() -> tuple[str, int]:
    """(download URL, year) of the newest `midYYYY` edition's workbook."""
    uri = ons.newest_edition(LA_DATASET, slug=LA_SLUG)
    year = int(re.fullmatch(LA_SLUG, uri.rstrip("/").rsplit("/", 1)[-1]).group(1))
    return ons.edition_file_url(uri), year


def read_local_authorities(file: Path, *, year: int, released: str | None = None) -> list[list[str]]:
    """`MYE4` as long rows: area code, name, geography, year, population. `year` is the edition's and must be the newest."""
    rows = sheets.read_sheet(file, LA_SHEET)
    for col, text in enumerate(["Code", "Name", "Geography", f"Mid-{year}"]):
        sheets.expect(rows, LA_HEADER_ROW, col, text, where=LA_SHEET)
    out = []
    seen = set()
    for code, name, geography, period, value in sheets.unpivot(
            rows, header_row=LA_HEADER_ROW, id_cols=[0, 1, 2], value_name="population", period_name="year",
            period=r"Mid-\d{4}"):
        if not _AREA_CODE.fullmatch(code):
            raise ValueError(f"{LA_SHEET}: {code!r} is not an area code")
        period_year = period.removeprefix("Mid-")
        if (code, period_year) in seen:
            raise ValueError(f"{LA_SHEET}: {code} appears twice")
        seen.add((code, period_year))
        out.append([code, name, geography, period_year,
                    _population(value, where=f"{LA_SHEET} {code} {period}")])
    if not out:
        raise ValueError(f"{LA_SHEET}: no data rows below the header")
    years = {int(r[3]) for r in out}
    if max(years) != year:
        raise ValueError(f"{LA_SHEET}: newest year is {max(years)}, expected {year}")
    _check_years(years, released=released)
    return out


# Neighbourhoods


def sheet_years(names: Sequence[str], *, file_name: str) -> dict[int, str]:
    """{year: sheet name} for the data sheets of one workbook, checked against the span in its file name."""
    span = re.fullmatch(LSOA_FILE, file_name)
    if not span:
        raise ValueError(f"{file_name} does not match {LSOA_FILE}")
    start, end = int(span.group(1)), int(span.group(2))
    found: dict[int, str] = {}
    for name in names:
        match = _DATA_SHEET.fullmatch(name)
        if not match:
            if _LOOKS_LIKE_DATA.search(name):
                raise ValueError(f"{file_name}: unexpected sheet name {name!r}; data sheets are named like 'Mid-2024 LSOA 2021'")
            continue
        year = int(match.group(1))
        if year in found:
            raise ValueError(f"{file_name}: two sheets for mid-{year}")
        found[year] = name
    if sorted(found) != list(range(start, end + 1)):
        raise ValueError(f"{file_name}: the file name covers {start} to {end} but the sheets cover "
                         f"{', '.join(str(y) for y in sorted(found)) or 'no years'}")
    return dict(sorted(found.items()))


def _whole(value, *, where: str) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return _population(sheets.clean(value), where=where)


def sheet_rows(rows, *, sheet: str, year: int, released: str, areas: Mapping[str, int],
               file_name: str = "") -> list[list[str]]:
    """One neighbourhood sheet as rows: code, name, authority code, year, `Total`, the edition's release date."""
    title = sheets.clean(rows[0][0]) if rows and rows[0] else ""
    if not title.endswith(f"mid-{year}"):
        raise ValueError(f"{sheet}: A1 is {title!r}, expected a title ending 'mid-{year}'")
    header = rows[LSOA_HEADER_ROW] if len(rows) > LSOA_HEADER_ROW else []
    lad_code = sheets.clean(header[0]) if header else ""
    lad = _LAD_CODE.fullmatch(lad_code)
    if not lad:
        raise ValueError(f"{sheet}: expected a header like 'LAD 2023 Code' at A4, found {lad_code!r}; the layout has moved")
    second = sheets.clean(header[1]) if len(header) > 1 else ""
    second_lad = _LAD_CODE.fullmatch(second)
    if second_lad:
        # Two-code layout (from the 1 December 2026 edition): `LAD 2025 Code`, `LAD 2023 Code`, `LAD Name`, then the
        # neighbourhood columns one place to the right. The older boundaries' code is kept, so every year stays on the
        # boundaries the earlier editions used.
        sheets.expect(rows, LSOA_HEADER_ROW, 2, "LAD Name", where=sheet)
        la_col = 0 if int(lad.group(1)) < int(second_lad.group(1)) else 1
        first = 3
    elif second == f"LAD {lad.group(1)} Name":
        la_col, first = 0, 2
    else:
        raise ValueError(f"{sheet}: B4 is {second!r} but A4 is {lad_code!r}; the layout has moved")
    for col, text in [(first, "LSOA 2021 Code"), (first + 1, "LSOA 2021 Name"), (first + 2, "Total")]:
        sheets.expect(rows, LSOA_HEADER_ROW, col, text, where=sheet)
    out = []
    seen = set()
    for r, raw in enumerate(rows[LSOA_HEADER_ROW + 1:], start=LSOA_HEADER_ROW + 1):
        cells = list(raw[:first + 3]) + [""] * (first + 3 - len(raw))
        if not any(sheets.clean(c) for c in raw):
            continue
        la_code, code, name = (sheets.clean(cells[c]) for c in (la_col, first, first + 1))
        if not _LSOA_CODE.fullmatch(code):
            raise ValueError(f"{sheet} {sheets.cell_ref(r, first)}: {code!r} is not a neighbourhood code")
        if not _LA_CODE.fullmatch(la_code):
            raise ValueError(f"{sheet} {sheets.cell_ref(r, la_col)}: {la_code!r} is not a local authority code")
        if code in seen:
            raise ValueError(f"{sheet}: repeated neighbourhood code {code}")
        seen.add(code)
        out.append([code, name, la_code, str(year), _whole(cells[first + 2], where=f"{sheet} {sheets.cell_ref(r, first + 2)}"), released])
    checks.check_area_counts(seen, areas, where=f"{file_name} {sheet}".strip())
    return out


def neighbourhoods(workbooks: Sequence[tuple[Path, str, str]], *, areas: Mapping[str, int] | None = None,
                   released: str | None = None) -> list[list[str]]:
    """Rows for every year across `workbooks`, each (path, published file name, edition release date), by year.

    Where a year is in two workbooks the later release wins. With `released` (the landing page's release date), the
    years must also run from 2011 without a gap and the newest must not be stale.
    """
    areas = AREAS if areas is None else areas
    taken: dict[int, tuple[str, str, int]] = {}
    by_year: dict[int, list[list[str]]] = {}
    for path, file_name, edition_released in sorted(workbooks, key=lambda w: w[2], reverse=True):
        book = CalamineWorkbook.from_path(str(path))
        years = sheet_years(book.sheet_names, file_name=file_name)
        end_year = max(years)
        for year, sheet in years.items():
            if year in taken:
                won_released, won_file, won_end = taken[year]
                if won_released == edition_released:
                    raise ValueError(f"mid-{year} is in two workbooks released on {edition_released} "
                                     f"({won_file} and {file_name}); cannot tell which is the revision")
                if won_end < end_year:
                    raise ValueError(
                        f"mid-{year} is in {won_file} (released {won_released}) and {file_name} (released "
                        f"{edition_released}); the later release ends at mid-{won_end} but the other runs to "
                        f"mid-{end_year}, so the edition dates and file names disagree on which is the revision")
                continue
            rows = book.get_sheet_by_name(sheet).to_python(skip_empty_area=False)
            by_year[year] = sheet_rows(rows, sheet=sheet, year=year, released=edition_released, areas=areas,
                                       file_name=file_name)
            del rows
            taken[year] = (edition_released, file_name, end_year)
    if not by_year:
        raise ValueError("no neighbourhood workbooks to read")
    if released is not None:
        try:
            _check_years(by_year, released=released)
        except ValueError as error:
            names = ", ".join(sorted(w[1] for w in workbooks))
            raise ValueError(f"{error}; the workbooks matching {LSOA_FILE} were {names}") from error
    return [row for year in sorted(by_year) for row in by_year[year]]


def _write(rows, target: Path) -> Path:
    with target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(rows)
    return target


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    la_released = ons.release_date(LA_DATASET)
    lsoa_released = ons.release_date(LSOA_DATASET)

    url, year = local_authority_file()
    la_file = http.download(url, workdir / url.rsplit("/", 1)[-1])
    la_rows = read_local_authorities(la_file, year=year, released=la_released)
    loaded = {LA_TABLE: replace_table(client, LA_TABLE, _write(la_rows, workdir / f"{LA_TABLE}.csv"), LA_SCHEMA)}

    books = []
    try:
        for uri, file_name, edition_released in ons.editions_with_file(LSOA_DATASET, file=LSOA_FILE):
            time.sleep(ons.PAUSE)
            path = http.download(f"{ons.BASE}/file?uri={uri}/{file_name}", workdir / file_name)
            books.append((path, file_name, edition_released))
        rows = neighbourhoods(books, released=lsoa_released)
    finally:
        for path, _, _ in books:
            path.unlink(missing_ok=True)
    loaded[LSOA_TABLE] = replace_table(client, LSOA_TABLE, _write(rows, workdir / f"{LSOA_TABLE}.csv"), LSOA_SCHEMA)
    return loaded
