"""Domestic energy performance certificates, England and Wales (MHCLG, Get energy performance of buildings data).

The bulk file is one zip of the whole register, rebuilt on the 1st of every month, behind a bearer token that a
person copies from their account page once (environment variable `EPC_API_TOKEN`, never logged). `GET
/api/files/domestic/csv/info` gives its size and `lastUpdated`, which is the edition (`snapshot 2026-11-01`).
`GET /api/files/domestic/csv` answers 302 with a pre-signed S3 address; the zip is fetched from there without the
token, and neither the token nor that address ever goes into a message.

The November 2026 zip is 8.3 GB: one `certificates-<year>.csv` per lodgement year from 2008 (19 files, about 29 GB
unzipped) and a `recommendations-<year>.csv` twin for each, which is skipped. Each certificates file is UTF-8
with no byte order mark, LF line ends, a lowercase header of 93 columns on row 1 and no footer. The header is
upper-cased and every column in `KEEP` must be in it exactly once; columns not in `KEEP` are dropped, so a new
publisher column is ignored, not loaded. The address columns (`NEVER`) are dropped as each row is read and never reach the
trimmed file, BigQuery or a message: their licence allows them only for energy performance purposes, and a
certificate tied to an address is personal data. The register's missing-value markers (`MISSING`, and any text
containing "for backward compatibility only") become empty.

Every certificate is kept, including expired and replaced ones; a home can have several. dbt keeps the newest
per UPRN. Each yearly file is streamed from the zip into one trimmed CSV in the run's temporary folder, which
is deleted after the load, and the zip is deleted as soon as it has been read.
"""

from __future__ import annotations

import csv
import io
import os
import re
import zipfile
from collections.abc import Iterable
from pathlib import Path

import requests

from loaders.bq import replace_table

TABLE = "energy_certificates"
API = "https://api.get-energy-performance-data.communities.gov.uk"
INFO_URL = f"{API}/api/files/domestic/csv/info"
FILE_URL = f"{API}/api/files/domestic/csv"
TOKEN_VARIABLE = "EPC_API_TOKEN"
TIMEOUT = 120
FIRST_YEAR = 2008

KEEP = [
    "UPRN", "UPRN_SOURCE", "LODGEMENT_DATE", "INSPECTION_DATE", "CURRENT_ENERGY_RATING",
    "CURRENT_ENERGY_EFFICIENCY", "POTENTIAL_ENERGY_RATING", "TOTAL_FLOOR_AREA", "PROPERTY_TYPE", "BUILT_FORM",
    "CONSTRUCTION_AGE_BAND", "TENURE", "TRANSACTION_TYPE", "MAIN_FUEL", "MAINS_GAS_FLAG",
    "NUMBER_HABITABLE_ROOMS", "LOCAL_AUTHORITY",
]
NEVER = {"ADDRESS1", "ADDRESS2", "ADDRESS3", "ADDRESS", "POSTCODE", "POSTTOWN"}
SCHEMA = [(c, "STRING") for c in KEEP]
# The data limitations page's markers for a value that was not recorded or not valid, matched in any case: the file
# writes "Not Recorded" where the page says "Not recorded".
MISSING = {"INVALID!", "NO DATA!", "N/A", "Not recorded", "null", "NULL"}
_MISSING = {marker.lower() for marker in MISSING}
BACKWARD_COMPATIBILITY = "for backward compatibility only"
_MEMBER = re.compile(r"certificates-(\d{4})\.csv")

assert not NEVER & set(KEEP), "an address column is in KEEP"


class TokenRefused(PermissionError):
    """The service refused the token (401 or 403)."""


def token() -> str:
    value = os.environ.get(TOKEN_VARIABLE, "").strip()
    if not value:
        raise RuntimeError(
            f"{TOKEN_VARIABLE} is not set: copy the token from your account page on "
            "get-energy-performance-data.communities.gov.uk (see the README)"
        )
    return value


def _api_get(url: str, **kwargs) -> requests.Response:
    """GET an API address with the token; a refusal raises naming the variable, never the token."""
    response = requests.get(url, headers={"Authorization": f"Bearer {token()}"}, timeout=TIMEOUT,
                            allow_redirects=False, **kwargs)
    if response.status_code in (401, 403):
        raise TokenRefused(f"{url} answered {response.status_code}: the token in {TOKEN_VARIABLE} was refused")
    return response


def info() -> dict:
    response = _api_get(INFO_URL)
    if response.status_code != 200:
        raise RuntimeError(f"{INFO_URL} answered {response.status_code}")
    return response.json()["data"]


def edition() -> str:
    return f"snapshot {info()['lastUpdated'][:10]}"


def download(target: Path) -> Path:
    """Stream the zip to `target`: the API's redirect is followed by hand so the token never goes to S3.

    The pre-signed address is a credential too, so no message names it.
    """
    response = _api_get(FILE_URL)
    location = response.headers.get("Location")
    if response.status_code not in (301, 302, 303, 307, 308) or not location:
        raise RuntimeError(f"{FILE_URL} answered {response.status_code}, not a redirect to the file")
    try:
        with requests.get(location, stream=True, timeout=TIMEOUT) as file:
            if file.status_code != 200:
                raise RuntimeError(f"the file store answered {file.status_code} for the energy certificate zip")
            expected = file.headers.get("Content-Length")
            written = 0
            with Path(target).open("wb") as handle:
                for chunk in file.iter_content(chunk_size=8 * 1024 * 1024):
                    written += handle.write(chunk)
    except requests.RequestException as error:
        raise RuntimeError(f"download of the energy certificate zip failed ({type(error).__name__})") from None
    if expected is not None and written != int(expected):
        raise IOError(f"download of the energy certificate zip was cut short: got {written} of {expected} bytes")
    return Path(target)


def yearly_members(names: Iterable[str]) -> dict[int, str]:
    """Lodgement year to member name for every certificates file; recommendations files are left out.

    The years must run without a gap from 2008, so a missing year cannot load quietly.
    """
    members = {}
    for name in names:
        match = _MEMBER.fullmatch(name)
        if match:
            members[int(match.group(1))] = name
    if not members:
        raise LookupError("the energy certificate zip has no certificates-<year>.csv files")
    expected = list(range(FIRST_YEAR, max(members) + 1))
    missing = [year for year in expected if year not in members]
    if missing or min(members) != FIRST_YEAR:
        raise LookupError(f"the energy certificate zip is missing years {missing or [FIRST_YEAR]}")
    return dict(sorted(members.items()))


def clean(value: str) -> str:
    value = value.strip()
    if value.lower() in _MISSING or BACKWARD_COMPATIBILITY in value.lower():
        return ""
    return value


def write_rows(lines: Iterable[str], writer, *, where: str) -> tuple[int, int]:
    """Write the kept columns of every row of one yearly file; returns (rows, rows with a UPRN)."""
    reader = csv.reader(lines)
    header = [name.strip().upper() for name in next(reader, [])]
    missing = [c for c in KEEP if c not in header]
    if missing:
        raise ValueError(f"{where}: header has no column {missing}")
    twice = [c for c in KEEP if header.count(c) > 1]
    if twice:
        raise ValueError(f"{where}: header has column {twice[0]!r} twice, so which one to keep is not known")
    index = [header.index(c) for c in KEEP]
    uprn = KEEP.index("UPRN")
    width = len(header)
    rows = with_uprn = 0
    for row in reader:
        if not row:
            continue
        if len(row) != width:
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {width}")
        kept = [clean(row[i]) for i in index]
        writer.writerow(kept)
        rows += 1
        with_uprn += bool(kept[uprn])
    return rows, with_uprn


def write_trimmed(source: Path, target: Path) -> dict[str, int]:
    """Stream every yearly file of the zip at `source` into `target`, header `KEEP`. Returns counts by file."""
    counts = {}
    with zipfile.ZipFile(source) as archive, Path(target).open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(KEEP)
        for name in yearly_members(archive.namelist()).values():
            with archive.open(name) as raw:
                lines = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                counts[name], _ = write_rows(lines, writer, where=name)
    return counts


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    token()
    source = workdir / "domestic-csv.zip"
    target = workdir / f"{TABLE}.csv"
    try:
        download(source)
        write_trimmed(source, target)
    finally:
        source.unlink(missing_ok=True)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA, skip_leading_rows=1)}
