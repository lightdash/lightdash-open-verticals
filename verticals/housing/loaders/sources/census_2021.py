"""Census 2021 topic summaries for 2021 neighbourhoods (LSOAs) in England and Wales, from the Nomis bulk files.

Office for National Statistics publishes each topic summary table as one zip on Nomis
(`https://www.nomisweb.co.uk/output/census/2021/census2021-<table id>.zip`), holding one CSV per
geography level. Only the neighbourhood file (`census2021-<table id>-lsoa.csv`) is read. Five tables:

  TS054   tenure of household
  TS003   household composition
  TS007A  age by five-year band
  TS063   occupation of usual residents in employment
  TS050   number of bedrooms

Each file is wide: `date` (the census year, always 2021), `geography` (the neighbourhood's ONS name),
`geography code`, then one column per category. They are loaded long into one table, `census_2021`:
`table_id, lsoa_code, lsoa_name, category, value`. `category` is the header text as published
(`Tenure of household: Owned: Owns outright`), with TS003's `; measures: Value` suffix removed.

Parent and child categories sit side by side (`Owned` and `Owned: Owns outright`), so summing every
category of a table double counts; nothing is summed here. ONS adds small random changes to counts
(cell key perturbation), so totals for the same area differ slightly between tables: shares must be
worked out within one table.

The census is a one-off snapshot of 21 March 2021 on fixed URLs, so the edition is always `2021`. Nomis
sends no `Content-Length` and no `Last-Modified`, so a cut-short download is caught by the checks
instead: every header must be exactly the published one, every value a whole number, every `date`
2021, each neighbourhood once, and each file must hold exactly the 2021 set (33,755 `E01`, 1,917 `W01`).
All five files are checked before the table is replaced.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import NamedTuple

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http

TABLE = "census_2021"
CENSUS_YEAR = "2021"
SUFFIX = "; measures: Value"
AREAS = checks.LSOA_2021
SCHEMA = [("table_id", "STRING"), ("lsoa_code", "STRING"), ("lsoa_name", "STRING"), ("category", "STRING"), ("value", "INT64")]
ID_COLUMNS = ("date", "geography", "geography code")
URL = "https://www.nomisweb.co.uk/output/census/2021/census2021-{}.zip"
_WHOLE = re.compile(r"[0-9]+")


class Table(NamedTuple):
    url: str
    header: tuple[str, ...]


def _table(table_id: str, categories: list[str], *, suffix: str = "") -> Table:
    return Table(URL.format(table_id.lower()), ID_COLUMNS + tuple(c + suffix for c in categories))


_TENURE = "Tenure of household: "
_HOUSEHOLD = "Household composition: "
_SINGLE = _HOUSEHOLD + "Single family household"
_AGE = "Age: "
_OCCUPATION = "Occupation (current): "
_BEDROOMS = "Number of bedrooms: "

TABLES: dict[str, Table] = {
    "TS054": _table("TS054", [
        _TENURE + "Total: All households",
        _TENURE + "Owned",
        _TENURE + "Owned: Owns outright",
        _TENURE + "Owned: Owns with a mortgage or loan",
        _TENURE + "Shared ownership",
        _TENURE + "Shared ownership: Shared ownership",
        _TENURE + "Social rented",
        _TENURE + "Social rented: Rents from council or Local Authority",
        _TENURE + "Social rented: Other social rented",
        _TENURE + "Private rented",
        _TENURE + "Private rented: Private landlord or letting agency",
        _TENURE + "Private rented: Other private rented",
        _TENURE + "Lives rent free",
    ]),
    "TS003": _table("TS003", [
        _HOUSEHOLD + "Total",
        _HOUSEHOLD + "One person household",
        _HOUSEHOLD + "One person household: Aged 66 years and over",
        _HOUSEHOLD + "One person household: Other",
        _SINGLE,
        _SINGLE + ": All aged 66 years and over",
        _SINGLE + ": Married or civil partnership couple",
        _SINGLE + ": Married or civil partnership couple: No children",
        _SINGLE + ": Married or civil partnership couple: Dependent children",
        _SINGLE + ": Married or civil partnership couple: All children non-dependent",
        _SINGLE + ": Cohabiting couple family",
        _SINGLE + ": Cohabiting couple family: No children",
        _SINGLE + ": Cohabiting couple family: With dependent children",
        _SINGLE + ": Cohabiting couple family: All children non-dependent",
        _SINGLE + ": Lone parent family",
        _SINGLE + ": Lone parent family: With dependent children",
        _SINGLE + ": Lone parent family: All children non-dependent",
        _SINGLE + ": Other single family household",
        _SINGLE + ": Other single family household: Other family composition",
        _HOUSEHOLD + "Other household types",
        _HOUSEHOLD + "Other household types: With dependent children",
        _HOUSEHOLD + "Other household types: Other, including all full-time students and all aged 66 years and over",
    ], suffix=SUFFIX),
    "TS007A": _table("TS007A", [
        _AGE + "Total",
        _AGE + "Aged 4 years and under",
        *(f"{_AGE}Aged {low} to {low + 4} years" for low in range(5, 85, 5)),
        _AGE + "Aged 85 years and over",
    ]),
    "TS063": _table("TS063", [
        _OCCUPATION + "Total: All usual residents aged 16 years and over in employment the week before the census",
        _OCCUPATION + "1. Managers, directors and senior officials",
        _OCCUPATION + "2. Professional occupations",
        _OCCUPATION + "3. Associate professional and technical occupations",
        _OCCUPATION + "4. Administrative and secretarial occupations",
        _OCCUPATION + "5. Skilled trades occupations",
        _OCCUPATION + "6. Caring, leisure and other service occupations",
        _OCCUPATION + "7. Sales and customer service occupations",
        _OCCUPATION + "8. Process, plant and machine operatives",
        _OCCUPATION + "9. Elementary occupations",
    ]),
    "TS050": _table("TS050", [
        _BEDROOMS + "Total: All households",
        _BEDROOMS + "1 bedroom",
        _BEDROOMS + "2 bedrooms",
        _BEDROOMS + "3 bedrooms",
        _BEDROOMS + "4 or more bedrooms",
    ]),
}


def member(table_id: str) -> str:
    """The neighbourhood file's name inside the table's zip."""
    return f"census2021-{table_id.lower()}-lsoa.csv"


def category(header: str) -> str:
    """The category for a published column header: the text as written, less TS003's measures suffix."""
    return header.removesuffix(SUFFIX)


def edition() -> str:
    return CENSUS_YEAR


def long_rows(table_id: str, lines: Iterable[str], *, areas: Mapping[str, int] | None = None) -> Iterator[list[str]]:
    """Long rows (table id, code, name, category, value) for one neighbourhood file, checking it as it goes.

    The area count is checked once the file is read, so the last rows are yielded before a short file raises;
    callers must read to the end before using what was written.
    """
    areas = AREAS if areas is None else areas
    where = f"{table_id} {member(table_id)}"
    expected = TABLES[table_id].header
    reader = csv.reader(lines)
    header = next(reader, [])
    checks.check_header(header, expected, where=where)
    categories = [category(h) for h in expected[3:]]
    codes: set[str] = set()
    for row in reader:
        if not row:
            continue
        if len(row) != len(expected):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(expected)}")
        year, name, code = row[0], row[1], row[2]
        if year != CENSUS_YEAR:
            raise ValueError(f"{where} line {reader.line_num}: date is {year!r}, expected {CENSUS_YEAR}")
        if code in codes:
            raise ValueError(f"{where}: repeated neighbourhood code {code}")
        codes.add(code)
        for column, value in zip(categories, row[3:]):
            if not _WHOLE.fullmatch(value):
                raise ValueError(f"{where} line {reader.line_num}: {column} {value!r} is not a whole number")
            yield [table_id, code, name, column, value]
    checks.check_area_counts(codes, areas, where=where)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        for table_id, table in TABLES.items():
            archive = http.download(table.url, workdir / f"census2021-{table_id.lower()}.zip")
            with zipfile.ZipFile(archive) as z:
                name = member(table_id)
                if name not in z.namelist():
                    raise LookupError(f"{archive.name} has no {name}; it has {z.namelist()}")
                with z.open(name) as raw:
                    writer.writerows(long_rows(table_id, io.TextIOWrapper(raw, encoding="utf-8", newline="")))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
