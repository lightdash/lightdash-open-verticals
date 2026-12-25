"""Environment Agency Risk of Flooding from Rivers and Sea (RoFRS): properties in areas at risk, England.

The data.gov.uk catalogue record for `SLUG` (read through the CKAN API, `CATALOGUE`) lists the one file,
`RoFRS_Properties_in_Areas_at_Risk.zip` (about 12 MB), on the Defra Data Services Platform; its address comes from
the record each run. The publisher updates "as needed". The edition label is the newest file date inside the zip
(member metadata, ISO, `2026-11-03` for the zip whose CSV is dated 13 October and product description 3 November
2026), so `edition()` downloads the zip; the catalogue's `revision` date is not used because it did not move when the
file was replaced (it still read 2026-06-18). The zip `edition()` fetched is reused by `load()` in the same run, so
it is downloaded once.

The zip holds `RoFRS_Properties_in_Areas_at_Risk/DATA/RoFRS_PropertiesAtRisk.csv` (about 104 MB, streamed from the
zip, never unzipped to disk) and a product description PDF. The CSV is UTF-8 with a byte order mark, CRLF, the header
on row 1, upper case as published (`HEADER`, checked exactly; the PDF spells two columns `Property_Type` and
`Risk_Band`). One row per property at risk, about 2.5 million (2,491,404 in the zip of 30 November 2026). Only properties in an area at risk are listed, so the file has no denominator.

Three columns are kept, under lower-case names (`COLUMNS`): `UPRN`, `PROPERTY_TYPE` and `RISK_BAND`. `TOPO_TOID`
(the OS building identifier) is dropped. A fifth column, `CONFIDENCE`, empty on every row, was in the file until
the zip of 30 November 2026 left it out.
`UPRN` is empty on about 242,000 rows, almost all non-residential or unclassified; those rows are kept so band totals
reconcile with the Environment Agency's national summary. `PROPERTY_TYPE` is `RES` (residential), `NRP`
(non-residential) or `UNC` (unclassified); `RISK_BAND` is one of four, note the lower-case "low" in `Very low`:

  High      3.3% or more chance of flooding a year
  Medium    1% to 3.3%
  Low       0.1% to 1%
  Very low  under 0.1%

The bands take flood defences into account. A new property type or band raises, a UPRN that is not digits raises,
and the file must hold at least `MINIMUM_ROWS` rows so a truncated download fails.
"""

from __future__ import annotations

import atexit
import csv
import io
import re
import shutil
import tempfile
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http

TABLE = "flood_risk_properties"
SLUG = "risk-of-flooding-from-rivers-and-sea-properties-in-areas-at-risk2"
CATALOGUE = f"https://ckan.publishing.service.gov.uk/api/action/package_show?id={SLUG}"
FILE_NAME = "RoFRS_Properties_in_Areas_at_Risk.zip"
MEMBER = "RoFRS_PropertiesAtRisk.csv"
HEADER = ["UPRN", "TOPO_TOID", "PROPERTY_TYPE", "RISK_BAND"]
COLUMNS = ["uprn", "property_type", "risk_band"]
SCHEMA = [("uprn", "INT64"), ("property_type", "STRING"), ("risk_band", "STRING")]
BANDS = ("Very low", "Low", "Medium", "High")
PROPERTY_TYPES = ("RES", "NRP", "UNC")
MINIMUM_ROWS = 2_000_000
_UPRN, _TYPE, _BAND = HEADER.index("UPRN"), HEADER.index("PROPERTY_TYPE"), HEADER.index("RISK_BAND")
_DIGITS = re.compile(r"[0-9]+")


def record() -> dict:
    return http.get_json(CATALOGUE)["result"]


def file_url(found: dict) -> str:
    urls = [r["url"] for r in found.get("resources", []) if r.get("name") == FILE_NAME]
    if len(urls) != 1:
        raise LookupError(f"expected one {FILE_NAME} in the catalogue record {SLUG}, found {len(urls)}")
    return urls[0]


# Zips fetched by `edition()`, by URL, so `load()` in the same run does not download again.
_downloads: dict[str, Path] = {}


def forget_downloads() -> None:
    for path in _downloads.values():
        shutil.rmtree(path.parent, ignore_errors=True)
    _downloads.clear()


def _fetch(url: str, workdir: Path | None = None) -> Path:
    if url in _downloads and _downloads[url].exists():
        return _downloads[url]
    if workdir is None:
        workdir = Path(tempfile.mkdtemp(prefix="ea_flood_risk-"))
        atexit.register(shutil.rmtree, workdir, True)
    _downloads[url] = http.download(url, Path(workdir) / "flood.zip")
    return _downloads[url]


def newest_member_date(archive: Path) -> str:
    """The latest modification date of any file (not folder) in the zip, as YYYY-MM-DD."""
    with zipfile.ZipFile(archive) as z:
        dates = [info.date_time[:3] for info in z.infolist() if not info.is_dir()]
    if not dates:
        raise LookupError(f"{FILE_NAME} holds no files")
    year, month, day = max(dates)
    return f"{year:04d}-{month:02d}-{day:02d}"


def edition() -> str:
    return newest_member_date(_fetch(file_url(record())))


def rows(lines: Iterable[str], *, minimum: int | None = None) -> Iterator[list[str]]:
    """The kept columns of every property row, checked. The row count is checked after the last row."""
    minimum = MINIMUM_ROWS if minimum is None else minimum
    where = "properties at risk"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=where)
    count = 0
    for raw in reader:
        if not raw:
            continue
        place = f"{where} line {reader.line_num}"
        if len(raw) != len(HEADER):
            raise ValueError(f"{place}: {len(raw)} cells, the header has {len(HEADER)}")
        uprn, kind, band = raw[_UPRN], raw[_TYPE], raw[_BAND]
        if uprn and not _DIGITS.fullmatch(uprn):
            raise ValueError(f"{place}: UPRN {uprn!r} is not digits")
        if kind not in PROPERTY_TYPES:
            raise ValueError(f"{place}: new property type {kind!r}")
        if band not in BANDS:
            raise ValueError(f"{place}: new risk band {band!r}")
        count += 1
        yield [uprn, kind, band]
    if count < minimum:
        raise ValueError(f"{where}: only {count} rows, expected at least {minimum}; the file looks truncated")


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    url = file_url(record())
    source = _fetch(url, workdir)
    target = workdir / f"{TABLE}.csv"
    try:
        with zipfile.ZipFile(source) as archive:
            members = [n for n in archive.namelist() if n.split("/")[-1] == MEMBER]
            if len(members) != 1:
                raise LookupError(f"expected one {MEMBER} in the zip, found {len(members)}")
            with archive.open(members[0]) as raw, target.open("w", newline="", encoding="utf-8") as out:
                lines = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                csv.writer(out).writerows(rows(lines))
    finally:
        source.unlink(missing_ok=True)
        _downloads.pop(url, None)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
