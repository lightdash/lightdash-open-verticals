"""Department for Energy Security and Net Zero: domestic electricity and gas consumption by neighbourhood (LSOA).

DESNZ publishes the series as tidy "stacked" CSVs on two gov.uk data set pages (`PAGES`), one per fuel. Each
page lists five files (region, local authority, LSOA, MSOA, non-domestic MSOA); the LSOA file is found by the
start of its attachment title (`TITLES`), never by file name, because the name carries the year range
(`elec_domestic_LSOA_stacked_2010-2024.csv`) and changes with every December release. The two titles differ
after the prefix (the gas one has a comma before the years), so only the prefix is matched.

Each file is CSV, Windows-1252 (not UTF-8: byte 0xF4 in `Ynys Môn`, a trailing 0xA0 in some Scottish names),
CRLF, header on row 1, 11 columns, one row per area per year: `Year`, local authority, MSOA and LSOA codes and
names, `Meters` (consuming meters), `Consumption_kWh`, and the mean and median per meter. The table is long:
`fuel` (`electricity` or `gas`) then the 11 published columns under `ons.raw_name` names, values as published.
On 28 November 2026 each file had 639,300 rows: 2010 to 2024, 41,730 areas a year to 2014 and 43,065 from 2015.

Every year is loaded and the years come from the `Year` column. The series changes neighbourhood vintage: from
2015 the rows are on the 2021 census areas (England and Wales) and 2022 data zones (Scotland, `S01`), before
that on the 2011 ones. So each year from 2015 must hold exactly the 33,755 English and 1,917 Welsh 2021
neighbourhoods; earlier years are only checked for known prefixes. The filter to 2021-vintage years for joins
is in staging, not here. Northern Ireland is not covered.

Kept as published: each year's `Unallocated` row (the text `Unallocated` in every code and name column: meters
that could not be placed or were moved there for disclosure control), and rows whose four measures are blank.

Electricity workbook cover sheet (`LSOA_domestic_elec_2010-2024.xlsx`, opened 28 November 2026; recon had
opened only the gas one):
- Year: "Half-hourly data (generally higher-consuming non-domestic meters) covers consumption over the calendar
  year (January to December). For Non-half hourly data (almost all domestic and the vast majority of
  non-domestic meters) the electricity years cover the months February to January (for example the 2024
  electricity year was February 2024 to January 2025)." Domestic figures are non-half-hourly profile 1 and 2
  meters, so a domestic electricity year runs February to the next January. (Gas years run mid-May to
  mid-May, and October to September before 2016, per the gas cover sheet.)
- No figures: "Where no figures are provided for a given LSOA this is because no domestic electricity meters
  were allocated to the LSOA", because none had a postcode matching it (including areas with no homes), or
  because they "were re-allocated to the 'Unallocated' row for disclosure control reasons (e.g. if there were
  fewer than 5 meters matched to the LSOA) or due to data quality issues".
- Also: "These statistics should not be aggregated to local authority, regional or country level", and "The
  statistics for the years 2015 onwards are revised each year", so the table is replaced in full each run.

Edition label: the later of the two pages' last-updated dates (`govuk.updated_at`), ISO.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import govuk, http, ons

TABLE = "energy_consumption_lsoa"
PAGES = {
    "electricity": "government/statistical-data-sets/stacked-electricity-consumption-statistics-data",
    "gas": "government/statistical-data-sets/stacked-gas-consumption-statistics-data",
}
TITLES = {
    "electricity": "Domestic electricity consumption by Lower Layer Super Output Area (LSOA)",
    "gas": "Domestic gas consumption by Lower Layer Super Output Area (LSOA)",
}
ENCODING = "cp1252"
HEADER = [
    "Year", "LA_code", "LA", "MSOA_code", "MSOA", "LSOA_code", "LSOA",
    "Meters", "Consumption_kWh", "Mean_consumption_kWh_per_meter", "Median_consumption_kWh_per_meter",
]
COLUMNS = ["fuel", *[ons.raw_name(h) for h in HEADER]]
if len(set(COLUMNS)) != len(COLUMNS):
    raise ValueError("two energy headers give the same raw column name")
SCHEMA = [
    ("fuel", "STRING"), ("year", "INT64"),
    *[(c, "STRING") for c in COLUMNS[2:8]],
    ("meters", "INT64"), ("consumption_kwh", "FLOAT64"),
    ("mean_consumption_kwh_per_meter", "FLOAT64"), ("median_consumption_kwh_per_meter", "FLOAT64"),
]
FIRST_YEAR = 2010
FIRST_2021_YEAR = 2015
AREAS_2021 = dict(checks.LSOA_2021)
PREFIXES = ("E01", "W01", "S01")
UNALLOCATED = "Unallocated"
_YEAR = re.compile(r"[0-9]{4}")
_WHOLE = re.compile(r"[0-9]+")
_CODE = re.compile(r"[EWS]01[0-9]{6}")
_LSOA = HEADER.index("LSOA_code")
_METERS = HEADER.index("Meters")


def rows(fuel: str, lines: Iterable[str], *, areas_2021: Mapping[str, int] | None = None) -> Iterator[list[str]]:
    """`[fuel, *row]` for every data row of one stacked LSOA file, checked, values unchanged.

    The years and each year's area counts are checked after the last row.
    """
    areas_2021 = AREAS_2021 if areas_2021 is None else areas_2021
    where = f"{fuel} LSOA file"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=where)
    codes: dict[int, set[str]] = defaultdict(set)
    for row in reader:
        if not row:
            continue
        if len(row) != len(HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(HEADER)}")
        if not _YEAR.fullmatch(row[0]):
            raise ValueError(f"{where} line {reader.line_num}: {row[0]!r} is not a year")
        year, code = int(row[0]), row[_LSOA]
        if code == UNALLOCATED:
            if any(v != UNALLOCATED for v in row[1:_METERS]):
                raise ValueError(f"{where} line {reader.line_num}: an Unallocated row with codes or names {row[1:_METERS]}")
        elif not _CODE.fullmatch(code):
            raise ValueError(f"{where} line {reader.line_num}: {code!r} is not a neighbourhood code")
        if code in codes[year]:
            raise ValueError(f"{where}: repeated neighbourhood in {year}: {code}")
        codes[year].add(code)
        place = f"{where} line {reader.line_num} ({year} {code})"
        if row[_METERS] and not _WHOLE.fullmatch(row[_METERS]):
            raise ValueError(f"{place}: Meters {row[_METERS]!r} is not a whole number")
        for i in range(_METERS + 1, len(HEADER)):
            checks.number(row[i], where=f"{place}: {HEADER[i]}")
        yield [fuel, *row]
    if not codes:
        raise ValueError(f"{where}: no data rows")
    checks.check_periods(list(codes), noun="year", show=str, first=FIRST_YEAR)
    for year in sorted(codes):
        areas = codes[year] - {UNALLOCATED}
        if year >= FIRST_2021_YEAR:
            checks.check_area_counts(areas, areas_2021, where=f"{fuel} {year}", allow={p for p in PREFIXES if p not in areas_2021})
        else:
            checks.check_area_counts(areas, {}, where=f"{fuel} {year}", allow=PREFIXES)


def edition() -> str:
    return max(govuk.updated_at(page) for page in PAGES.values())


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    sources = {}
    for fuel, page in PAGES.items():
        attachment = govuk.find_attachment(govuk.attachments(page), title_startswith=TITLES[fuel])
        sources[fuel] = http.download(attachment.url, workdir / attachment.filename, headers=http.BROWSER_HEADERS)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        for fuel, source in sources.items():
            with source.open(newline="", encoding=ENCODING) as raw:
                writer.writerows(rows(fuel, raw, areas_2021=AREAS_2021))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
