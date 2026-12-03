"""Department for Education, Get Information about Schools: all establishment data, a chosen set of columns.

The register is published as a new CSV every day at a fixed address with the date in it,
`.../edubasealldata{YYYYMMDD}.csv`. A date with no file answers 404, so the newest file is found by trying
today (UK calendar day) and stepping back a day at a time for up to seven days; any other non-200 status
raises. The probe is a GET whose body is not read, because the server answers HEAD with 500.

The file is Windows-1252 (curly apostrophes are byte 0x92), CRLF, one row per establishment ever registered
(open and closed, England plus Welsh, offshore and overseas rows), `URN` unique. The publisher warns that the
columns and their order can change, so columns are found by name, never by position, and every name in `KEEP`
must appear exactly once or the load stops. `KEEP` is identity and type, size (January school census) and
place, without the street address lines (`Street`, `Locality`, `Address3`, `Town`). The head teacher's name
and the telephone number (`HeadFirstName`, `HeadLastName`, `TelephoneNum`) are never read into the output.

Values load as text, exactly as published: missing values are empty, dates are `dd-mm-yyyy`, and area codes
keep the publisher's placeholders (`999999999`, `L99999999`, `M99999999` in `LSOA (code)`). `LSOA (code)` and
`MSOA (code)` are the 2021 set. `LA (code)` is the three-digit DfE number, not an ONS code.

Edition label: the date in the file name, ISO (`2026-11-28`).
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http, ons

TABLE = "schools_register"
URL = "https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata{day:%Y%m%d}.csv"
DAYS = 7
UK = ZoneInfo("Europe/London")
ENCODING = "cp1252"

KEEP = [
    # Identity and type
    "URN", "LA (code)", "LA (name)", "EstablishmentNumber", "EstablishmentName",
    "TypeOfEstablishment (code)", "TypeOfEstablishment (name)",
    "EstablishmentTypeGroup (code)", "EstablishmentTypeGroup (name)",
    "EstablishmentStatus (code)", "EstablishmentStatus (name)", "OpenDate", "CloseDate",
    "PhaseOfEducation (code)", "PhaseOfEducation (name)", "StatutoryLowAge", "StatutoryHighAge",
    "Gender (name)", "ReligiousCharacter (name)", "AdmissionsPolicy (name)", "OfficialSixthForm (name)",
    "NurseryProvision (name)", "Trusts (code)", "Trusts (name)", "UKPRN", "LastChangedDate",
    # Size
    "SchoolCapacity", "CensusDate", "NumberOfPupils", "NumberOfBoys", "NumberOfGirls", "PercentageFSM", "FSM",
    # Place
    "County (name)", "Postcode", "GOR (code)", "GOR (name)",
    "DistrictAdministrative (code)", "DistrictAdministrative (name)",
    "AdministrativeWard (code)", "AdministrativeWard (name)",
    "ParliamentaryConstituency (code)", "ParliamentaryConstituency (name)",
    "UrbanRural (code)", "UrbanRural (name)", "GSSLACode (name)", "Easting", "Northing",
    "MSOA (name)", "LSOA (name)", "MSOA (code)", "LSOA (code)", "UPRN", "Country (name)",
]
NEVER = ("HeadFirstName", "HeadLastName", "TelephoneNum")


def check_keep(keep: list[str]) -> None:
    """Refuse any head teacher column (every name starting `Head`) or the telephone number."""
    refused = [name for name in keep if name.startswith("Head") or name in NEVER]
    if refused:
        raise ValueError(f"a head teacher or telephone column is in KEEP: {refused}")


check_keep(KEEP)
COLUMNS = [ons.raw_name(h) for h in KEEP]
if len(set(COLUMNS)) != len(COLUMNS):
    raise ValueError("two kept register columns give the same raw column name")
SCHEMA = [(c, "STRING") for c in COLUMNS]
_URN = KEEP.index("URN")


def file_url(day: date) -> str:
    return URL.format(day=day)


def _today() -> date:
    return datetime.now(UK).date()


def _status(url: str) -> int:
    """HTTP status of a GET of `url`, without reading the body."""
    with requests.get(url, headers=http.BROWSER_HEADERS, timeout=http.TIMEOUT, stream=True) as response:
        return response.status_code


def newest_date(today: date | None = None) -> date:
    """The newest day, from `today` back over seven days, whose file exists. 404 steps back; any other failure raises."""
    today = _today() if today is None else today
    for back in range(DAYS):
        day = today - timedelta(days=back)
        url = file_url(day)
        status = _status(url)
        if status == 200:
            return day
        if status != 404:
            raise RuntimeError(f"{url} answered HTTP {status}")
    raise LookupError(f"no register file in the seven days to {today.isoformat()} (every date answered 404)")


def edition() -> str:
    return newest_date().isoformat()


def rows(lines: Iterable[str]) -> list[list[str]]:
    """The `KEEP` columns of every data row, in `KEEP` order, found by header name, with URN checked unique."""
    where = "Get Information about Schools register"
    reader = csv.reader(lines)
    header = next(reader, [])
    positions = []
    for name in KEEP:
        found = [i for i, h in enumerate(header) if h == name]
        if len(found) != 1:
            raise ValueError(f"{where}: column {name!r} appears {len(found)} times in the header, expected once")
        positions.append(found[0])
    out = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(header)}")
        kept = [row[i] for i in positions]
        if not kept[_URN]:
            raise ValueError(f"{where} line {reader.line_num}: blank URN")
        out.append(kept)
    checks.check_unique(out, key=[_URN], label="URN")
    return out


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    day = newest_date()
    url = file_url(day)
    source = http.download(url, workdir / url.rsplit("/", 1)[-1], headers=http.BROWSER_HEADERS)
    target = workdir / f"{TABLE}.csv"
    with source.open(newline="", encoding=ENCODING) as raw:
        data = rows(raw)
    with target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(data)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
