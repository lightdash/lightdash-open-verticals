"""Police recorded crime and anti-social behaviour, street level, England and Wales (data.police.uk).

data.police.uk publishes one zip a month holding the last 36 months: `LATEST` redirects to the dated file
(`https://policeuk-data.s3.amazonaws.com/archive/2026-09.zip`, about 1.7 GB), and the `YYYY-MM` in that address is
the edition. Members are `YYYY-MM/YYYY-MM-<force slug>-street.csv`, `-outcomes.csv` and `-stop-and-search.csv`,
one folder per month; only the street files are read. The whole zip is downloaded once and each street member is
streamed from it, never unzipped to disk. Forces back-fill earlier months, so both tables are replaced in full.

Each street file is UTF-8 with no byte order mark, CRLF, the header on row 1 (`STREET_HEADER`, checked exactly),
one row per crime or incident. `Month` must equal the member's folder, and `Crime type` must be one of the 14 in
`CRIME_TYPES`, so a new category stops the load. `LSOA code` is the 2021 neighbourhood the anonymised map point falls
in, not the force area (Dyfed-Powys has points in England, British Transport Police points are everywhere); it is
empty where the crime could not be placed (`Location` reads `No Location`), and those rows are kept under an empty
code so totals reconcile.

Two tables:
- `police_crime`: rows counted in the loader by month (`YYYY-MM-01`), force slug (from the member name), LSOA code
  and crime type.
- `police_force_months`: one row per street file present, with its data row count. A force and month with no file
  has no row: Greater Manchester publishes nothing, and other forces have gaps (see the README data notes). A
  missing force and month is "not published", never zero; dbt builds the coverage flag from this table.

Northern Ireland members are skipped (no LSOA codes; this project covers England and Wales). A force slug that is
not in the `police_force_areas` seed, `btp` or `northern-ireland` raises, and the street files' months must be 36
consecutive months ending at the edition.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http

LATEST = "https://data.police.uk/data/archive/latest.zip"
CRIME_TABLE = "police_crime"
MONTHS_TABLE = "police_force_months"
SEED = Path(__file__).resolve().parents[2] / "dbt" / "seeds" / "police_force_areas.csv"
STREET_HEADER = ["Crime ID", "Month", "Reported by", "Falls within", "Longitude", "Latitude", "Location",
                 "LSOA code", "LSOA name", "Crime type", "Last outcome category", "Context"]
CRIME_TYPES = {
    "Anti-social behaviour", "Bicycle theft", "Burglary", "Criminal damage and arson", "Drugs", "Other crime",
    "Other theft", "Possession of weapons", "Public order", "Robbery", "Shoplifting", "Theft from the person",
    "Vehicle crime", "Violence and sexual offences",
}
WINDOW_MONTHS = 36
TRANSPORT_POLICE = "btp"
NORTHERN_IRELAND = "northern-ireland"
CRIME_SCHEMA = [("month", "DATE"), ("force_slug", "STRING"), ("lsoa_code", "STRING"), ("crime_type", "STRING"),
                ("crimes", "INT64")]
MONTHS_SCHEMA = [("month", "DATE"), ("force_slug", "STRING"), ("street_rows", "INT64")]
_EDITION = re.compile(r"/([0-9]{4}-[0-9]{2})\.zip$")
_MEMBER = re.compile(r"([0-9]{4}-[0-9]{2})/([0-9]{4}-[0-9]{2})-([a-z-]+?)-(street|outcomes|stop-and-search)\.csv")
_FOLDER = re.compile(r"[0-9]{4}-[0-9]{2}/")
_MONTH = STREET_HEADER.index("Month")
_LSOA = STREET_HEADER.index("LSOA code")
_TYPE = STREET_HEADER.index("Crime type")


def _dated_archive() -> tuple[str, str]:
    """(dated archive URL, its YYYY-MM edition) from where `LATEST` redirects."""
    url = http.final_url(LATEST)
    match = _EDITION.search(url)
    if not match:
        raise ValueError(f"{LATEST} redirects to {url}, which has no YYYY-MM edition")
    return url, match.group(1)


def edition() -> str:
    return _dated_archive()[1]


def street_member(name: str) -> tuple[str, str] | None:
    """(month, force slug) for a street file, None for a folder or another file type; anything else raises."""
    if _FOLDER.fullmatch(name):
        return None
    match = _MEMBER.fullmatch(name)
    if not match:
        raise ValueError(f"unexpected member {name!r} in the police archive")
    folder, month, slug, kind = match.groups()
    if folder != month:
        raise ValueError(f"{name}: folder {folder} but file {month}")
    return (month, slug) if kind == "street" else None


def known_forces(seed: Path = SEED) -> set[str]:
    with seed.open(newline="", encoding="utf-8") as handle:
        return {row["force_slug"] for row in csv.DictReader(handle)}


def check_forces(slugs: set[str], known: set[str]) -> None:
    unknown = sorted(set(slugs) - set(known) - {TRANSPORT_POLICE, NORTHERN_IRELAND})
    if unknown:
        raise ValueError(f"forces not in the police force areas seed: {unknown}")


def _number(month: str) -> int:
    year, mon = month.split("-")
    return int(year) * 12 + int(mon) - 1


def _label(number: int) -> str:
    return f"{number // 12}-{number % 12 + 1:02d}"


def check_window(months: Iterable[str], *, edition: str) -> None:
    """Raise unless `months` are exactly `WINDOW_MONTHS` consecutive months ending at `edition`."""
    numbers = sorted({_number(m) for m in months})
    checks.check_periods(numbers, noun="month", show=_label, count=WINDOW_MONTHS)
    if numbers[-1] != _number(edition):
        raise ValueError(f"newest month {_label(numbers[-1])} but the archive is {edition}")


def count_street_file(lines: Iterable[str], *, month: str, force_slug: str) -> Counter:
    """Rows of one street file counted by (LSOA code, crime type), checked."""
    where = f"{month}/{month}-{force_slug}-street.csv"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), STREET_HEADER, where=where)
    counts: Counter = Counter()
    for row in reader:
        if not row:
            continue
        if len(row) != len(STREET_HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(STREET_HEADER)}")
        if row[_MONTH] != month:
            raise ValueError(f"{where} line {reader.line_num}: Month {row[_MONTH]!r}, expected {month!r}")
        if row[_TYPE] not in CRIME_TYPES:
            raise ValueError(f"{where} line {reader.line_num}: new crime type {row[_TYPE]!r}")
        counts[(row[_LSOA], row[_TYPE])] += 1
    return counts


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    url, label = _dated_archive()
    source = http.download(url, workdir / f"{label}.zip")
    crime_file, months_file = workdir / f"{CRIME_TABLE}.csv", workdir / f"{MONTHS_TABLE}.csv"
    with zipfile.ZipFile(source) as archive:
        members = {}
        for name in archive.namelist():
            found = street_member(name)
            if found:
                members[found] = name
        check_forces({slug for _, slug in members}, known_forces())
        check_window({month for month, _ in members}, edition=label)
        with crime_file.open("w", newline="", encoding="utf-8") as crime_out, \
                months_file.open("w", newline="", encoding="utf-8") as months_out:
            crime, months = csv.writer(crime_out), csv.writer(months_out)
            for month, slug in sorted(members):
                if slug == NORTHERN_IRELAND:
                    continue
                with archive.open(members[(month, slug)]) as raw:
                    counts = count_street_file(io.TextIOWrapper(raw, encoding="utf-8", newline=""),
                                               month=month, force_slug=slug)
                day = f"{month}-01"
                crime.writerows([day, slug, code, kind, n] for (code, kind), n in sorted(counts.items()))
                months.writerow([day, slug, sum(counts.values())])
    return {
        CRIME_TABLE: replace_table(client, CRIME_TABLE, crime_file, CRIME_SCHEMA),
        MONTHS_TABLE: replace_table(client, MONTHS_TABLE, months_file, MONTHS_SCHEMA),
    }
