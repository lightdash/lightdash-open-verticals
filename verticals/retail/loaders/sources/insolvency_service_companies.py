"""Company insolvencies in Great Britain by month, kind of insolvency and industry, from the Insolvency Service.

The Insolvency Service publishes company insolvency statistics every month. Each release comes with a record-level
file: one row per company that entered insolvency in England, Wales or Scotland since January 2016, with the month
it was registered, the kind of insolvency and the company's industry code (SIC 2007, down to five digits). The
loader finds the newest release from the releases collection page, downloads its record-level zip and counts the
records, so company names and numbers are never stored.

Raw columns: `month, register_location, case_type, sic_section, sic_division, sic_class, sic_subclass, is_bulk,
insolvencies`. One row per combination that has at least one insolvency. `sic_class` is the four-digit code, which
is what the retail sector mapping uses; codes the publisher could not fill are kept as `NA`.

Edition: the newest month covered, as `YYYY-MM`. Each release revises earlier months, so the whole file is reloaded.

Guards: the CSV must have the expected columns, the metadata must name the Open Government Licence, the file must
hold at least `MINIMUM_RECORDS` records and every month from January 2016 to the newest, and every month must look
like `YYYY-MM`.

The file is not UTF-8: some company names carry Latin-1 accents, so it is decoded as Latin-1.

Licence: Open Government Licence v3.0. Source: Insolvency Service (compulsory liquidations) and Companies House
(all other insolvencies).
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import Counter
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_periods
from loaders.sources import http

COLLECTION = "https://www.gov.uk/government/collections/company-insolvency-statistics-releases"
TABLE = "company_insolvencies"
SCHEMA: Schema = [
    ("month", "DATE"), ("register_location", "STRING"), ("case_type", "STRING"), ("sic_section", "STRING"),
    ("sic_division", "STRING"), ("sic_class", "STRING"), ("sic_subclass", "STRING"), ("is_bulk", "BOOL"),
    ("insolvencies", "INT64"),
]
COLUMNS = ("company_number", "company_name", "register_location", "case_type", "month_registered", "sic07_1_digit",
           "sic07_2_digit", "sic07_3_digit", "sic07_4_digit", "sic07_5_digit", "is_bulk")
FIRST_MONTH = (2016, 1)
MINIMUM_RECORDS = 150_000

_RELEASE = re.compile(r'href="(/government/statistics/company-insolvencies-([a-z]+)-(\d{4}))"')
_RECORDS = re.compile(r'href="(https://assets\.publishing\.service\.gov\.uk/[^"]*Record-level[^"]*\.zip)"')
_MONTH = re.compile(r"\d{4}-\d{2}")
_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"), 1)}


def latest_release(html: str) -> tuple[str, str]:
    """(absolute URL of the newest release page, its month `YYYY-MM`) from the releases collection page."""
    found = [((int(year), _MONTHS[name]), path) for path, name, year in _RELEASE.findall(html) if name in _MONTHS]
    if not found:
        raise ValueError("the collection page links no monthly release")
    (year, month), path = max(found)
    return "https://www.gov.uk" + path, f"{year}-{month:02d}"


def records_link(html: str) -> str:
    found = _RECORDS.findall(html)
    if not found:
        raise ValueError("the release page links no record-level zip")
    return found[0]


def check_licence(metadata: str) -> None:
    if "Open Government Licence" not in metadata:
        raise ValueError("the metadata no longer names the Open Government Licence; check the terms before loading")


def count(text: str) -> tuple[list[list], int]:
    """Rows counted by month, location, kind and industry, and the number of records read."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    counts: Counter = Counter()
    records = 0
    for row in reader:
        month = row["month_registered"].strip()
        if not _MONTH.fullmatch(month):
            raise ValueError(f"{month!r} is not a month like 2026-10")
        key = (f"{month}-01", row["register_location"].strip(), row["case_type"].strip(), row["sic07_1_digit"].strip() or "NA",
               row["sic07_2_digit"].strip() or "NA", row["sic07_4_digit"].strip() or "NA", row["sic07_5_digit"].strip() or "NA",
               "true" if row["is_bulk"].strip().upper() == "Y" else "false")
        counts[key] += 1
        records += 1
    return [list(key) + [n] for key, n in sorted(counts.items())], records


def check_months(rows: list[list], newest: str) -> None:
    numbers = sorted({int(r[0][:4]) * 12 + int(r[0][5:7]) - 1 for r in rows})
    show = lambda n: f"{n // 12}-{n % 12 + 1:02d}"  # noqa: E731
    check_periods(numbers, noun="month", show=show, first=FIRST_MONTH[0] * 12 + FIRST_MONTH[1] - 1)
    if show(numbers[-1]) != newest:
        raise ValueError(f"the release is for {newest} but its newest month is {show(numbers[-1])}")


def _get(url: str) -> str:
    response = requests.get(url, headers=http.BROWSER_HEADERS, timeout=http.TIMEOUT)
    response.raise_for_status()
    return response.text


def edition() -> str:
    return latest_release(_get(COLLECTION))[1]


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    page, newest = latest_release(_get(COLLECTION))
    archive = http.download(records_link(_get(page)), workdir / "insolvencies.zip", headers=http.BROWSER_HEADERS)
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        data = next((n for n in names if n.lower().endswith(".csv") and "metadata" not in n.lower()), None)
        meta = next((n for n in names if "metadata" in n.lower()), None)
        if data is None or meta is None:
            raise ValueError(f"the zip should hold the records and a metadata file, but holds {names}")
        check_licence(bundle.read(meta).decode("latin-1"))
        rows, records = count(bundle.read(data).decode("latin-1"))
    if records < MINIMUM_RECORDS:
        raise ValueError(f"only {records} records, expected at least {MINIMUM_RECORDS}; the file looks truncated")
    check_months(rows, newest)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
