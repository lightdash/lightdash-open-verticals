"""Valuation Office Agency council tax stock of properties: dwellings by band, property type and build period.

Published once a year (late September) in the gov.uk collection `government/collections/valuation-office-council-tax-statistics`,
one page per edition (`government/statistics/council-tax-stock-of-properties-2026`). The newest page is found through the
gov.uk content API (see `govuk.py`). Three attachments are used, matched by the start of their title because the file names
changed between editions (`CTSOP_1_1.zip` in 2026, `CTSOP1.1.zip` in 2025):

  CTSOP1.1:  properties by Council Tax band                       -> voa_council_tax_stock_band
  CTSOP3.1:  properties by band and property type (and bedrooms)  -> voa_council_tax_stock_property_type
  CTSOP4.1:  properties by band and build period                  -> voa_council_tax_stock_build_period

Each zip holds one folder with one CSV (`CTSOP1_1_2026_03_31.csv`) and a notes workbook. The CSV name carries the snapshot
date. All three files cover every geography level in one file, so the tables are named for what they count, not for the
level. A later dbt model filters on `geography`.

The brief for this task described three files "at LSOA, MSOA and local authority level". The real release has no such
split: LSOA, MSOA, local authority and the totals sit together in each file, told apart by the `geography` column. This
module therefore writes one table per file and applies the area minimums per geography level inside each file.

What each column means (from the publisher's `CSV_Metadata.xlsx` and the per-zip notes workbooks, read for this loader)

  geography        the level of the row. LSOA and MSOA are 2021 census areas, LAUA a local, unitary, metropolitan or London
                   borough authority, CTYMET a county grouping of local authorities (the 29 shire counties, metropolitan
                   counties, Inner London and Outer London; Wales has none), REGL an English region, NATL a country
                   (England and Wales are two rows), ENGWAL England and Wales together, UNMD the properties whose postcode
                   could not be matched to an area (ecode `UNMATCHED`).
  ba_code          Valuation Office billing authority code, four digits with leading zeros, text. Only local authority rows
                   have one; the publisher writes `N/A` elsewhere and that is loaded as empty. Merged authorities are
                   explained in the notes workbook (for example Cumberland, Dorset, Buckinghamshire).
  ecode            the 9-character ONS code of the area. Kept as published.
  area_name        the area's name. Kept as published.
  band             (3.1 and 4.1 only) Council Tax band `A` to `H`, `I` (Wales only: its rows
                   are the Welsh areas plus the England and Wales and unmatched rows, none for English areas), and
                   `All`, the total over bands. 1.1 has no band column: it is wide by band instead.
  band_a to band_i (1.1) counts of properties in each band; `band_i` is empty for every English area (published as `[z]`).
  bungalow_N, flat_mais_N, house_terraced_N, house_semi_N, house_detached_N
                   (3.1) counts of that property type with N bedrooms, N being 1 to 5 and 6 meaning six or more.
                   `_unkw` is bedrooms unknown and `_total` is the whole type.
  annexe, caravan_houseboat_mobilehome, unknown
                   (3.1) counts of further property types; `unknown` is type not known.
  bp_pre_1900, bp_1900_1918, bp_1919_1929, bp_1930_1939, bp_1945_1954, bp_1955_1964, bp_1965_1972, bp_1973_1982,
  bp_1983_1992, bp_1993_1999, bp_2000_2008, bp_2009 .. bp_<snapshot year>, bp_unkw
                   (4.1) counts by build period. The first eleven are ranges (there is no column for
                   1940 to 1944), then one column per year, one more each edition. `bp_unkw` is unknown.
  all_properties   the total number of properties in the row. This is the figure to use for totals.

Which rows are totals. Counting rows in a file adds nothing up on its own, because the geography levels overlap:
ENGWAL contains NATL, NATL contains REGL, REGL contains LAUA and LAUA contains MSOA, which contain LSOA (CTYMET is a
second grouping of the same local authorities). Filter to one `geography` before summing. Within a file, `band` = `All`
(3.1 and 4.1) and `all_properties` and the `_total` columns (3.1) are totals of other columns in the same row. Counts are
rounded to the nearest 10, so small areas do not add to their parents. Suppressed cells (`[c]`, confidential) and cells
that do not apply (`[z]`, band I in England) are loaded as empty, never zero. 4.1's 2026 edition publishes `bp_2022`,
`bp_2023`, `bp_2024` as single years (the metadata workbook still names a combined `bp_2022_2024` for the earlier
files), so the year columns follow the snapshot year and the header is checked against that exact list.

Types are text for geography, ba_code, ecode, area_name and band, and whole numbers for every count.

Edition label: the year at the end of the release page path plus the date the page was last updated (`2026, 2026-09-24`),
so a corrected re-publication in the same year is loaded again. The snapshot is 31 March of that year.

Guards: the newest release must be this year's from 2 November (the snapshot is 31 March and the Valuation Office publishes
in September, so by November a release still for last year means a missed or withdrawn edition), and last year's before
then; every file's title date, file name date and the release year must
agree; each header must be exactly the expected columns (4.1's year columns end at the snapshot year); every row has the
header's width; every count is a whole number or a suppression marker; only known geographies and bands may appear (a new
one stops the load) and the main ones must all be present; the key (geography, area code and band) must be unique; each
file must hold at least 30,000 LSOAs, 6,500 MSOAs and 300 local authorities; all three files must list the same areas.
All three files are found, downloaded and checked before the first table is replaced.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from loaders.bq import Schema, replace_table
from loaders.checks import check_minimum, check_unique
from loaders.sources import govuk, http

COLLECTION = "government/collections/valuation-office-council-tax-statistics"
TITLE_PREFIX = "Council Tax: stock of properties"

HEAD = ["geography", "ba_code", "ecode", "area_name"]
BAND_COLUMNS = [f"band_{letter}" for letter in "abcdefghi"]
TYPES = ["bungalow", "flat_mais", "house_terraced", "house_semi", "house_detached"]
OTHER_TYPES = ["annexe", "caravan_houseboat_mobilehome", "unknown"]
BUILD_RANGES = ["bp_pre_1900", "bp_1900_1918", "bp_1919_1929", "bp_1930_1939", "bp_1945_1954", "bp_1955_1964",
                "bp_1965_1972", "bp_1973_1982", "bp_1983_1992", "bp_1993_1999", "bp_2000_2008"]
FIRST_BUILD_YEAR = 2009

GEOGRAPHIES = {"ENGWAL", "NATL", "REGL", "CTYMET", "LAUA", "MSOA", "LSOA", "UNMD"}
MAIN_GEOGRAPHIES = GEOGRAPHIES - {"CTYMET", "UNMD"}
BANDS = {"A", "B", "C", "D", "E", "F", "G", "H", "I", "All"}
MAIN_BANDS = BANDS - {"I"}

# Distinct areas each file must hold at a level, and what the area codes at that level look like.
MIN_AREAS = {"LSOA": 30000, "MSOA": 6500, "LAUA": 300}
AREA_CODE = {"LSOA": r"[EW]01[0-9]{6}", "MSOA": r"[EW]02[0-9]{6}", "LAUA": r"[EW]0[6-9][0-9]{6}"}
SUPPRESSED = {"[c]", "[z]"}


@dataclass(frozen=True)
class File:
    table: str
    title_prefix: str  # attachment title starts with this
    member_stem: str  # CSV name before the snapshot date
    kind: str  # "band" (wide by band), "type" or "period"; the last two have a band column

    @property
    def has_band(self) -> bool:
        return self.kind != "band"

    @property
    def member_folder(self) -> str:
        return re.sub(r"^(CTSOP)(\d)_(\d)$", r"\1_\2_\3", self.member_stem)


FILES = [
    File("voa_council_tax_stock_band", "CTSOP1.1:", "CTSOP1_1", "band"),
    File("voa_council_tax_stock_property_type", "CTSOP3.1:", "CTSOP3_1", "type"),
    File("voa_council_tax_stock_build_period", "CTSOP4.1:", "CTSOP4_1", "period"),
]

_SLUG_YEAR = re.compile(r"-([0-9]{4})$")
_TITLE_DATE = re.compile(r"\bat ([0-9]{1,2} [A-Z][a-z]+ [0-9]{4})\s*$")
_NAME_DATE = re.compile(r"_([0-9]{4})_([0-9]{2})_([0-9]{2})\.csv$")
_NUMBER = re.compile(r"[0-9]+")
_BA_CODE = re.compile(r"[0-9]{4}")


def _today() -> date:
    return date.today()


def release_year(page_path: str) -> int:
    match = _SLUG_YEAR.search(page_path)
    if not match:
        raise LookupError(f"release page {page_path} names no year at the end of its path")
    return int(match.group(1))


def newest_release() -> str:
    return govuk.latest_release(COLLECTION, title_startswith=TITLE_PREFIX)


def edition() -> str:
    page = newest_release()
    return f"{release_year(page)}, {govuk.updated_at(page)}"


def snapshot_from_title(title: str) -> date:
    match = _TITLE_DATE.search(title)
    if not match:
        raise LookupError(f"no snapshot date at the end of the title {title!r}")
    return datetime.strptime(match.group(1), "%d %B %Y").date()


def snapshot_from_name(name: str) -> date:
    match = _NAME_DATE.search(name)
    if not match:
        raise LookupError(f"no snapshot date in the file name {name!r}")
    return date(*(int(g) for g in match.groups()))


def check_release_current(year: int, today: date) -> None:
    """Raise if the newest release is not the one the publishing calendar says should be out.

    The snapshot is 31 March and the Valuation Office publishes in September of the same year. From 2 November (a month
    of grace after September) the newest release must be this year's; before that, last year's is current.
    """
    required = today.year if today > date(today.year, 11, 1) else today.year - 1
    if year < required:
        raise ValueError(f"the newest release is for {year}, but by {today.isoformat()} the {required} release (snapshot "
                         f"31 March {required}, published in September) should be out")


def check_snapshot(snapshot: date, *, release: int) -> None:
    if snapshot.year != release:
        raise ValueError(f"snapshot {snapshot.isoformat()} is not in the year of the release; the release is {release}")


def expected_header(spec: File, year: int) -> list[str]:
    """The exact column list of a file for a snapshot in `year`."""
    if spec.kind == "band":
        return HEAD + BAND_COLUMNS + ["all_properties"]
    if spec.kind == "type":
        counts = [f"{t}_{n}" for t in TYPES for n in [*range(1, 7), "unkw", "total"]]
        return HEAD + ["band"] + counts + OTHER_TYPES + ["all_properties"]
    years = [f"bp_{y}" for y in range(FIRST_BUILD_YEAR, year + 1)]
    return HEAD + ["band"] + BUILD_RANGES + years + ["bp_unkw", "all_properties"]


def schema(spec: File, year: int) -> Schema:
    text = set(HEAD) | {"band"}
    return [(name, "STRING" if name in text else "INT64") for name in expected_header(spec, year)]


def _without_bom(lines):
    first = True
    for line in lines:
        yield line.lstrip("﻿") if first else line
        first = False


def check_categories(seen: set[str], known: set[str], main: set[str], *, column: str, name: str) -> None:
    """Raise if a value appears that is not known, or a main value has gone."""
    if seen - known:
        raise ValueError(f"{name}: {column} values added: {sorted(seen - known)}; known values are {sorted(known)}")
    if main - seen:
        raise ValueError(f"{name}: {column} values missing: {sorted(main - seen)}")


def convert(source, spec: File, target: Path, *, snapshot: date, min_areas: dict[str, int] | None = None,
            name: str | None = None) -> dict[str, set[str]]:
    """Check every row of one CSV and write it, cleaned, to `target` with a header row.

    `source` is an iterable of text lines (a BOM on the first is ignored). Suppression markers and the `N/A` billing
    authority code become empty. Returns the area codes seen at each geography level.
    """
    name = name or spec.member_stem
    min_areas = MIN_AREAS if min_areas is None else min_areas
    reader = csv.reader(_without_bom(source))
    header = [cell.strip() for cell in next(reader, [])]
    expected = expected_header(spec, snapshot.year)
    for position, column in enumerate(expected):
        found = header[position] if position < len(header) else None
        if found != column:
            raise ValueError(f"{name}: column {position + 1} should be {column}, found {found}")
    if len(header) != len(expected):
        raise ValueError(f"{name}: header has {len(header)} columns, expected {len(expected)}")

    numeric_from = len(HEAD) + (1 if spec.has_band else 0)
    band_at = len(HEAD) if spec.has_band else None
    areas: dict[str, set[str]] = {}
    bands: set[str] = set()
    keys: list[tuple[str, ...]] = []
    area_bands: dict[tuple[str, str], set[str]] = {}
    filled = [False] * len(header)
    count = 0
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(header)
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"{name}: line {reader.line_num} has {len(row)} cells, the header has {len(header)}")
            geography, ba_code, ecode = row[0], row[1], row[2]
            if not ecode.strip():
                raise ValueError(f"{name}: line {reader.line_num} has no ecode")
            if ba_code == "N/A":
                row[1] = ""
            elif not _BA_CODE.fullmatch(ba_code):
                raise ValueError(f"{name}: line {reader.line_num}: ba_code {ba_code!r} is neither four digits nor N/A")
            for position in range(numeric_from, len(row)):
                cell = row[position]
                if cell in SUPPRESSED:
                    row[position] = ""
                elif not _NUMBER.fullmatch(cell):
                    raise ValueError(f"{name}: line {reader.line_num}: {header[position]} {cell!r} is not a whole number")
                else:
                    filled[position] = True
            areas.setdefault(geography, set()).add(ecode)
            if band_at is not None:
                bands.add(row[band_at])
                area_bands.setdefault((geography, ecode), set()).add(row[band_at])
            keys.append((geography, ecode) + ((row[band_at],) if band_at is not None else ()))
            writer.writerow(row)
            count += 1
    if not count:
        raise ValueError(f"{name} holds no data rows")

    empty = [header[i] for i in range(numeric_from, len(header)) if not filled[i]]
    if empty:
        raise ValueError(f"{name}: {empty[0]} has no value in any row; the column is empty or wholly suppressed")
    check_categories(set(areas), GEOGRAPHIES, MAIN_GEOGRAPHIES, column="geography", name=name)
    if band_at is not None:
        check_categories(bands, BANDS, MAIN_BANDS, column="band", name=name)
        for (geography, ecode), seen in area_bands.items():
            if MAIN_BANDS - seen:
                raise ValueError(f"{name}: {geography} {ecode} has no band {sorted(MAIN_BANDS - seen)[0]}; every area must carry bands A to H and All")
    check_unique(keys, key=list(range(len(keys[0]))), label="geography, area code" + (", band" if band_at is not None else ""))
    for level, minimum in min_areas.items():
        check_minimum(areas.get(level, set()), AREA_CODE[level], minimum=minimum, where=f"{name} {level}", what="area")
    return areas


def check_same_areas(by_table: dict[str, dict[str, set[str]]]) -> None:
    """Raise if the files do not list the same areas at every level."""
    (first_table, first), *rest = by_table.items()
    for table, areas in rest:
        if areas != first:
            levels = sorted(set(areas) | set(first))
            level = next(l for l in levels if areas.get(l, set()) != first.get(l, set()))
            diff = sorted(areas.get(level, set()) ^ first.get(level, set()))[:3]
            raise ValueError(f"{table} and {first_table} list different areas at {level} level, for example {diff}")


def _read_zip(archive: Path, spec: File, workdir: Path, release: int, title: str) -> tuple[Path, dict[str, set[str]]]:
    pattern = re.compile(rf"(?:.*/)?{spec.member_stem}_[0-9]{{4}}_[0-9]{{2}}_[0-9]{{2}}\.csv")
    with zipfile.ZipFile(archive) as z:
        members = [n for n in z.namelist() if pattern.fullmatch(n)]
        if len(members) != 1:
            raise LookupError(f"{len(members)} files named like {spec.member_stem}_YYYY_MM_DD.csv in {archive.name}, expected one: {z.namelist()}")
        member = members[0]
        from_name, from_title = snapshot_from_name(member), snapshot_from_title(title)
        if from_name != from_title:
            raise ValueError(f"{member}: the file name says {from_name.isoformat()} but the title says {from_title.isoformat()}")
        check_snapshot(from_name, release=release)
        with z.open(member) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8", newline="")
            areas = convert(text, spec, workdir / f"{spec.table}.csv", snapshot=from_name, name=member)
    return workdir / f"{spec.table}.csv", areas


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    page = newest_release()
    year = release_year(page)
    check_release_current(year, _today())
    items = govuk.attachments(page)
    found = {spec.table: govuk.find_attachment(items, title_startswith=spec.title_prefix) for spec in FILES}

    # Download and check every file first. Nothing is replaced in the warehouse until all three are whole.
    cleaned: dict[str, Path] = {}
    areas: dict[str, dict[str, set[str]]] = {}
    for spec in FILES:
        attachment = found[spec.table]
        archive = http.download(attachment.url, workdir / f"{spec.member_stem}.zip")
        cleaned[spec.table], areas[spec.table] = _read_zip(archive, spec, workdir, year, attachment.title)
    check_same_areas(areas)

    return {spec.table: replace_table(client, spec.table, cleaned[spec.table], schema(spec, year), skip_leading_rows=1)
            for spec in FILES}
