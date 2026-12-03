"""ONS Annual Survey of Hours and Earnings, Table 8: earnings by local authority of residence.

One zip of about 22 workbooks per reference year, each year published as a provisional edition in
October and a revised one a year later, so the loader walks every edition the landing page lists
(see `loaders.sources.ons`), picks one per year and reads one workbook from each. Editions run from
2002 to the current provisional year. Edition slugs are irregular (`2026provisional`, `2025revised`,
`2016`, `2011revisedbasedonsoc2010`, `2006consistentw_007methodology`); the year is the first four
digits. Where a year has several editions the best is chosen on the status of the workbook inside it
(`PROV - ` or `REVISED - ` in its file name, or the slug only when the name has neither), not on the
slug: editions are tried in slug order (revised, then plain, then provisional, newest listed first on a
tie) and the first whose workbook is not provisional wins, so a later one is never downloaded. A year
whose workbooks are all provisional keeps the first. The load prints the edition chosen for each year. Every
request pauses three seconds, so a full load takes some minutes.

The workbook is `Table 8.7a`, annual pay, gross, for all employee jobs, estimates (the `b` files are
coefficients of variation). Its file name has runs of spaces and, in some editions, a `PROV - ` or
`REVISED - ` prefix or a folder; it is `.xls` before 2023 and `.xlsx` after. The sheet is `All`.
Row 1 is a title, rows 3 to 5 are a three row header (row 5 is the one that names columns) and data
starts on row 6, one row per area. Columns A to Q are `Description`, `Code`, number of jobs (thousand),
`Median`, its annual change, `Mean`, its annual change and the percentiles 10, 20, 25, 30, 40, 60, 70,
75, 80 and 90. The loader reads the median (column D) and the lower quartile, which is the
25th percentile (column J). Column R must be empty; a colour key sits further right (columns S onward) and
is ignored. Footnotes follow the data, and a data row after them raises.

Codes are written with a leading apostrophe (`'K02000001`) from 2022. In 2002 to 2015 the 16 aggregate
rows (United Kingdom, Great Britain, England and Wales, England, Wales, Scotland, Northern Ireland and
the nine English regions) have no code, and the `Not Classified` row never has one, so `area_code` is
empty for those 17 rows a year (just `Not Classified` from 2016) and they can only be told apart by
name. Before 2012 authorities carry old three digit numeric codes instead of ONS codes. All are kept
as published, with edge spaces and apostrophes stripped. Each year uses that year's local authorities. Missing values (`x`, `..`, `:`) become empty,
never zero.

`year` is the reference year (April). `is_provisional` is `true` when the chosen edition is a
provisional one, read from the workbook's file name (`PROV - `) and, if that has no prefix, from the
edition slug. Guards: the years run from 2002, the earliest edition listed, without a gap to the release year;
each year holds at least 300 local authority rows (ONS codes E06, E07, E08, E09 and W06, or the old
three digit numeric codes); values must be plain numbers. The table is replaced in full, and nothing
is replaced unless every edition was read.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import NamedTuple

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import http, ons

DATASET = "/employmentandlabourmarket/peopleinwork/earningsandworkinghours/datasets/placeofresidencebylocalauthorityashetable8"
TABLE = "ashe_earnings"
SHEET = "All"
HEADER = ["area_code", "area_name", "year", "measure", "value", "is_provisional"]
SCHEMA = [(c, "FLOAT64" if c == "value" else "BOOL" if c == "is_provisional" else "STRING") for c in HEADER]
MEASURE_COLUMNS = {"median": 3, "lower_quartile": 9}
# header text expected in row 5 (index 4) of the sheet, by column
EXPECTED_HEADER = {0: "Description", 1: "Code", 3: "Median", 5: "Mean", 7: "10", 8: "20", 9: "25", 10: "30", 16: "90"}
LAST_COLUMN = 16  # Q
MISSING = {"x"}
FIRST_YEAR = 2002  # the earliest edition the publisher lists
MIN_AUTHORITIES = 300
AUTHORITY_CODE = r"E0[6-9]\d{6}|W06\d{6}|\d{3}"  # ONS codes, or the numeric codes used before 2012


def slugs() -> list[str]:
    return [uri.rstrip("/").rsplit("/", 1)[-1] for uri in ons.edition_uris(DATASET)]


def edition() -> str:
    """The newest edition's slug, for example `2026provisional`."""
    return slugs()[0]


def _year(slug: str) -> int:
    match = re.match(r"\d{4}", slug)
    if not match:
        raise ValueError(f"edition {slug!r} does not start with a year")
    return int(match.group())


def _rank(slug: str) -> int:
    lowered = slug.lower()
    return 0 if "provisional" in lowered else 2 if "revised" in lowered else 1


def rank_editions(listed: list[str]) -> dict[int, list[str]]:
    """Editions per year, best slug first: revised, then plain, then provisional; the order listed breaks ties."""
    by_year: dict[int, list[str]] = {}
    for slug in listed:
        by_year.setdefault(_year(slug), []).append(slug)
    return {year: sorted(slugs, key=lambda s: -_rank(s)) for year, slugs in by_year.items()}


def extract_table(zip_file: Path, target: Path, slug: str) -> tuple[Path, str]:
    """Write the one `Table 8.7a` workbook in the zip into `target`; return it and its name in the zip.

    The file is saved under a fixed name, never a name from the zip, so nothing can land outside `target`.
    """
    with zipfile.ZipFile(zip_file) as archive:
        found = [n for n in archive.namelist() if re.search(r"8\.7a", n) and re.search(r"\.xlsx?$", n, re.I)]
        if len(found) != 1:
            raise LookupError(f"expected one Table 8.7a workbook in the {slug} zip, found {found}")
        name = found[0]
        target.mkdir(parents=True, exist_ok=True)
        file = target / f"{slug}{Path(name).suffix.lower()}"
        file.write_bytes(archive.read(name))
    return file, Path(name).name


def check_title(rows, *, where: str) -> None:
    """The title (spread over A1 and C1 in some editions) must name Table 8.7a, annual gross pay, all employee jobs."""
    title = re.sub(r"\s+", "", " ".join(sheets.clean(c) for c in rows[0] if c)).lower()
    if not ("table8.7a" in title and "annualpay-gross" in title and "forallemployeejobs" in title):
        raise ValueError(f"{where}: expected the title in A1 to name Table 8.7a, annual gross pay for all employee jobs; "
                         f"found {sheets.clean(rows[0][0])!r}; the layout has moved")


def is_provisional(member: str, slug: str) -> bool:
    """Whether an edition is provisional: from the workbook's file name, falling back to the slug."""
    name = member.upper()
    if name.startswith("PROV"):
        return True
    if name.startswith("REVISED"):
        return False
    return "provisional" in slug.lower()


def _number(value, *, where: str) -> str:
    text = sheets.clean(value)
    return "" if text in MISSING else checks.number(text, where=where)


def read_workbook(file: Path, member: str, *, year: int, slug: str = "") -> list[list[str]]:
    """Rows [area code, area name, year, measure, value, is_provisional] for one edition's workbook."""
    stamp = re.search(r"(\d{4})\.xlsx?$", member, re.I)
    if not stamp or int(stamp.group(1)) != year:
        raise ValueError(f"{member!r} should end in the edition year {year}, not {stamp.group(1) if stamp else 'no year'}")
    rows = sheets.read_sheet(file, SHEET)
    check_title(rows, where=SHEET)
    sheets.expect(rows, 3, 7, "Percentiles", where=SHEET)
    for col, text in EXPECTED_HEADER.items():
        sheets.expect(rows, 4, col, text, where=SHEET)
    sheets.expect(rows, 4, LAST_COLUMN + 1, "", where=SHEET)
    provisional = "true" if is_provisional(member, slug) else "false"
    out, footnotes = [], False
    for number, raw in enumerate(rows[5:], start=6):
        cells = list(raw[: LAST_COLUMN + 2]) + [""] * (LAST_COLUMN + 2 - len(raw))
        text = [sheets.clean(c) for c in cells]
        if any(text[LAST_COLUMN + 1 :]):
            raise ValueError(f"{SHEET} row {number}: a value in column R beside the table; the layout has moved")
        if not any(text[1 : LAST_COLUMN + 1]):
            footnotes = footnotes or bool(text[0])  # only a description: the first footnote row
            continue
        if footnotes:
            raise ValueError(f"{SHEET} row {number}: a data row after the footnotes ({text[0]!r}); the layout has moved")
        if not text[0]:
            raise ValueError(f"{SHEET} row {number}: no area name")
        code = text[1].lstrip("'")
        for measure, col in MEASURE_COLUMNS.items():
            out.append([code, text[0], str(year), measure, _number(cells[col], where=f"{SHEET} {sheets.cell_ref(number - 1, col)}"), provisional])
    if not out:
        raise ValueError(f"{SHEET}: no data rows below the header")
    checks.check_minimum({r[0] for r in out}, AUTHORITY_CODE, minimum=MIN_AUTHORITIES, where=f"{SHEET} {year}", what="local authority")
    return out


class Found(NamedTuple):
    slug: str
    member: str
    provisional: bool
    rows: list


def check_years(rows: list[list[str]], *, released: str) -> None:
    """Years run from the earliest edition without a gap; the newest is no older than the year before the release."""
    checks.check_periods([int(r[2]) for r in rows], noun="year", show=str, first=FIRST_YEAR,
                         newest_floor=int(released[:4]) - 1, release=released, tolerance="a year")


def load(client, workdir: Path) -> dict[str, int]:
    released = ons.release_date(DATASET)
    ranked = rank_editions(slugs())
    Path(workdir).mkdir(parents=True, exist_ok=True)
    rows: list[list[str]] = []
    for year, candidates in sorted(ranked.items(), reverse=True):
        read: list[Found] = []
        for slug in candidates:
            url = ons.edition_file_url(f"{DATASET}/{slug}", suffix=".zip")
            archive = http.download(url, Path(workdir) / f"ashe_{slug}.zip")
            workbook, member = extract_table(archive, Path(workdir) / "ashe", slug)
            found = Found(slug, member, is_provisional(member, slug), read_workbook(workbook, member, year=year, slug=slug))
            read.append(found)
            if not found.provisional:
                break
        chosen = next((f for f in read if not f.provisional), read[0])
        print(f"ashe_earnings {year}: {chosen.slug} ({'provisional' if chosen.provisional else 'revised'})")
        rows += chosen.rows
    checks.check_unique(rows, key=[0, 1, 2, 3], label="area code, area name, year, measure")
    check_years(rows, released=released)
    csv_file = sheets.write_csv([HEADER, *rows], Path(workdir) / "ashe_earnings.csv")
    return {TABLE: replace_table(client, TABLE, csv_file, SCHEMA, skip_leading_rows=1)}
