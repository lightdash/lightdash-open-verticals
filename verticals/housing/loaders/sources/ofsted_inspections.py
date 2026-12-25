"""Ofsted state-funded school inspections and outcomes, management information: latest inspection per school.

Ofsted publishes a monthly snapshot on one gov.uk statistical data set page. Its attachment list holds more
than 400 files back to 2014, not in date order, and writes the month in the title three ways (`31 Jan 2026`,
`30 Sep 2026`, `31 October 2026`), so the file is the attachment whose title starts "Management information -
state-funded schools - latest inspections as at " with the newest date at the end of the title
(`govuk.newest_dated_attachment`). File names are just as irregular and are not used.

The CSV is UTF-8 with a byte order mark, one row per open state-funded school in England (independent schools
are not in it), 76 columns, `URN` unique. Every column is loaded as text, names from the published headers
(`ons.raw_name`), and the header is checked exactly. The first header became `Web Link (opens in new window)` with
the 30 November 2026 file; its raw column stays `web_link` (`RAW_NAMES`). It sits two inspection regimes side by side: the report
card framework from November 2025 (evaluation areas graded `Exceptional` to `Urgent improvement`, no overall
grade) and the previous framework (grades `1` to `4`, `Not judged`), plus the latest ungraded inspection.
Inspection columns can describe a predecessor school (the "relate to the URN of the current school?" columns).
Dates are `dd/mm/yyyy` text.

Missing values are the text `NULL` ("No data available", per the workbook's Guidance sheet) and load empty.
The three category of concern columns also use a blank, which the same Guidance sheet defines as "Not in a
category of concern"; those blanks load as the text `none recorded`, so "no concern" stays apart from "no
such inspection" (empty).

Edition label: the "as at" date in the title, ISO (`2026-10-31`).
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import govuk, http, ons

TABLE = "ofsted_inspections"
PAGE = "government/statistical-data-sets/monthly-management-information-ofsteds-school-inspections-outcomes"
TITLE = "Management information - state-funded schools - latest inspections as at "
MISSING = "NULL"
NONE_RECORDED = "none recorded"

HEADER = [
    # The school
    "Web Link (opens in new window)", "URN", "LAESTAB", "School name", "Ofsted phase", "Type of education", "School open date",
    "Admissions policy", "Sixth form", "Designated religious character", "Religious ethos", "Faith grouping",
    "Ofsted region", "Region", "Local authority", "Parliamentary constituency", "Postcode",
    "Multi-academy trust UID", "Multi-academy trust name", "Academy sponsor UID", "Academy sponsor name",
    "The income deprivation affecting children index (IDACI) quintile", "Total number of pupils",
    "Statutory lowest age", "Statutory highest age",
    # Latest full inspection under the report card framework
    "Inspection number of latest full inspection", "Inspection type", "Inspection type grouping",
    "Event type grouping", "Inspection start date", "Publication date",
    "Does the latest full inspection relate to the URN of the current school?",
    "URN at time of latest full inspection", "LAESTAB at time of latest full inspection",
    "School name at time of latest full inspection", "School type at time of latest full inspection",
    "Category of concern", "Safeguarding standards", "Inclusion", "Curriculum and teaching", "Achievement",
    "Attendance and behaviour", "Personal development and wellbeing", "Early years (where applicable)",
    "Post-16 provision (where applicable)", "Leadership and governance",
    # Latest graded inspection under the previous framework (OEIF)
    "Inspection number of latest OEIF graded inspection", "Inspection type of latest OEIF graded inspection",
    "Inspection type grouping of latest OEIF graded inspection", "Event type grouping of latest OEIF graded inspection",
    "Inspection start date of latest OEIF graded inspection", "Publication date of latest OEIF graded inspection",
    "Does the latest OEIF graded inspection relate to the URN of the current school?",
    "URN at time of latest OEIF graded inspection", "LAESTAB at time of latest OEIF graded inspection",
    "School name at time of latest OEIF graded inspection", "School type at time of latest OEIF graded inspection",
    "Latest OEIF category of concern", "Latest OEIF overall effectiveness", "Latest OEIF quality of education",
    "Latest OEIF behaviour and attitudes", "Latest OEIF personal development",
    "Latest OEIF effectiveness of leadership and management", "Latest OEIF safeguarding is effective?",
    "Latest OEIF early years provision (where applicable)", "Latest OEIF sixth form provision (where applicable)",
    # Latest ungraded inspection
    "Latest ungraded inspection number", "Date of latest ungraded inspection", "Ungraded inspection publication date",
    "Does the ungraded inspection relate to the URN of the current school?", "URN at time of ungraded inspection",
    "LAESTAB at time of ungraded inspection", "School name at time of ungraded inspection",
    "School type at time of ungraded inspection", "Ungraded inspection overall outcome",
    "Most recent category of concern",
]
# Headers whose raw column keeps an earlier name, so a reworded header does not rename a loaded column.
RAW_NAMES = {"Web Link (opens in new window)": "web_link"}
COLUMNS = [RAW_NAMES.get(h) or ons.raw_name(h) for h in HEADER]
if len(set(COLUMNS)) != len(COLUMNS):
    raise ValueError("two Ofsted headers give the same raw column name")
SCHEMA = [(c, "STRING") for c in COLUMNS]
# Blank here means "Not in a category of concern" (workbook Guidance sheet), unlike NULL.
CONCERN = ("Category of concern", "Latest OEIF category of concern", "Most recent category of concern")
_CONCERN = {HEADER.index(h) for h in CONCERN}
_URN = HEADER.index("URN")


def newest_file() -> tuple[govuk.Attachment, date]:
    """The "latest inspections" CSV with the newest "as at" date in its title, and that date."""
    return govuk.newest_dated_attachment(govuk.attachments(PAGE), title_startswith=TITLE)


def edition() -> str:
    return newest_file()[1].isoformat()


def _cell(i: int, value: str) -> str:
    if value == MISSING:
        return ""
    if value == "" and i in _CONCERN:
        return NONE_RECORDED
    return value


def rows(lines: Iterable[str]) -> list[list[str]]:
    """Every data row, checked, with `NULL` empty and blank categories of concern as `none recorded`."""
    where = "Ofsted latest inspections"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=where)
    out = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(HEADER)}")
        if row[_URN] in ("", MISSING):
            raise ValueError(f"{where} line {reader.line_num}: blank URN")
        out.append([_cell(i, value) for i, value in enumerate(row)])
    checks.check_unique(out, key=[_URN], label="URN")
    return out


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    attachment, _ = newest_file()
    source = http.download(attachment.url, workdir / attachment.filename, headers=http.BROWSER_HEADERS)
    with source.open(newline="", encoding="utf-8-sig") as raw:
        data = rows(raw)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(data)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
