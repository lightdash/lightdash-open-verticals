"""English Indices of Deprivation for 2021 neighbourhoods (LSOAs), File 7 of the newest edition.

Ministry of Housing, Communities and Local Government publishes each edition as a page in the gov.uk
collection `government/collections/english-indices-of-deprivation`, titled exactly "English indices of
deprivation YYYY" (2025, 2019, 2015, 2010; reports and guidance in the same collection have longer
titles). The page with the highest year is the newest edition. Its attachment whose title starts
`File 7:` is one CSV with every rank, score and decile and the population denominators, one row per
neighbourhood: the code and name, the local authority district (2024 boundaries), then Score, Rank and
Decile for the overall index (IMD), its seven domains, the two supplementary indices (IDACI, IDAOPI) and
six sub-domains, then four mid-2022 population counts. 56 columns.

Columns are the published headers turned into raw names (`ons.raw_name`). Rank 1 and decile 1 are the
most deprived. Ranks are relative within England and must never be pooled with the Welsh index, and the
editions are not a time series, so only the newest is loaded. Scores are loaded as published but are not
meant for arithmetic across domains.

The header is checked exactly as published, including column 37, which the publisher cut short
(`... 10% of LSO`); a "corrected" header stops the load so the column names cannot drift unnoticed. Every
measure must be a plain number (scores) or a whole number (ranks, deciles, population), with no blanks,
and the file must hold exactly the 33,755 English 2021 neighbourhoods, each once.

Edition label: the year in the page title and the date the page was last updated (`2025, 2025-11-17`), so
a corrected file reissued on the same page is loaded again. The asset URL changes on every reissue and is
read from the content API each run.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import govuk, http, ons

TABLE = "english_deprivation"
COLLECTION = "government/collections/english-indices-of-deprivation"
EDITION_TITLE = re.compile(r"English indices of deprivation (\d{4})")
FILE_TITLE = "File 7:"
AREAS = {"E01": checks.LSOA_2021["E01"]}

_RANK = "Rank (where 1 is most deprived)"
_DECILE = "Decile (where 1 is most deprived 10% of LSOAs)"


def _measures(name: str, *, score: str = "Score", decile: str = _DECILE) -> list[str]:
    return [f"{name} {score}", f"{name} {_RANK}", f"{name} {decile}"]


HEADER = [
    "LSOA code (2021)", "LSOA name (2021)", "Local Authority District code (2024)", "Local Authority District name (2024)",
    *_measures("Index of Multiple Deprivation (IMD)"),
    *_measures("Income", score="Score (rate)"),
    *_measures("Employment", score="Score (rate)"),
    *_measures("Education, Skills and Training"),
    *_measures("Health Deprivation and Disability"),
    *_measures("Crime"),
    *_measures("Barriers to Housing and Services"),
    *_measures("Living Environment"),
    *_measures("Income Deprivation Affecting Children Index (IDACI)", score="Score (rate)"),
    *_measures("Income Deprivation Affecting Older People (IDAOPI)", score="Score (rate)"),
    # Cut short in the file itself; kept as published.
    *_measures("Children and Young People Sub-domain", decile="Decile (where 1 is most deprived 10% of LSO"),
    *_measures("Adult Skills Sub-domain"),
    *_measures("Geographical Barriers Sub-domain"),
    *_measures("Wider Barriers Sub-domain"),
    *_measures("Indoors Sub-domain"),
    *_measures("Outdoors Sub-domain"),
    "Total population: mid 2022",
    "Dependent Children aged 0-15: mid 2022",
    "Older population aged 60 and over: mid 2022",
    "Working age population 18-66 (for use with Employment Deprivation Domain): mid 2022",
]
COLUMNS = [ons.raw_name(h) for h in HEADER]
if len(set(COLUMNS)) != len(COLUMNS):
    raise ValueError("two File 7 headers give the same raw column name")
TEXT_COLUMNS = 4
_SCORE = {i for i, h in enumerate(HEADER) if i >= TEXT_COLUMNS and " Score" in h}
SCHEMA = [(c, "STRING" if i < TEXT_COLUMNS else "FLOAT64" if i in _SCORE else "INT64") for i, c in enumerate(COLUMNS)]
_WHOLE = re.compile(r"[0-9]+")
_CODE = re.compile(r"[EW][0-9]{8}")


def newest_release() -> tuple[str, int]:
    """(page path, year) of the collection's non-withdrawn page titled exactly "English indices of deprivation YYYY" with the highest year."""
    documents = http.get_json(govuk.API + COLLECTION).get("links", {}).get("documents", [])
    found = []
    for document in documents:
        match = EDITION_TITLE.fullmatch(" ".join(document.get("title", "").split()))
        if match and not document.get("withdrawn") and "base_path" in document:
            found.append((int(match.group(1)), document["base_path"].lstrip("/")))
    if not found:
        raise LookupError(f"{COLLECTION} lists no page titled 'English indices of deprivation YYYY'")
    year, path = max(found)
    return path, year


def edition() -> str:
    path, year = newest_release()
    return f"{year}, {govuk.updated_at(path)}"


def rows(lines: Iterable[str], *, areas: Mapping[str, int] | None = None) -> Iterator[list[str]]:
    """Every data row of File 7, checked, values unchanged. The area count is checked after the last row."""
    areas = AREAS if areas is None else areas
    where = "File 7"
    reader = csv.reader(lines)
    checks.check_header(next(reader, []), HEADER, where=where)
    codes: set[str] = set()
    for row in reader:
        if not row:
            continue
        if len(row) != len(HEADER):
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {len(HEADER)}")
        code = row[0]
        if not _CODE.fullmatch(code):
            raise ValueError(f"{where} line {reader.line_num}: {code!r} is not a neighbourhood code")
        if code in codes:
            raise ValueError(f"{where}: repeated neighbourhood code {code}")
        codes.add(code)
        for i in range(TEXT_COLUMNS, len(HEADER)):
            value = row[i]
            ok = checks.PLAIN_NUMBER.fullmatch(value) if i in _SCORE else _WHOLE.fullmatch(value)
            if not ok:
                kind = "a plain number" if i in _SCORE else "a whole number"
                raise ValueError(f"{where} line {reader.line_num} ({code}): {HEADER[i]} {value!r} is not {kind}")
        yield row
    checks.check_area_counts(codes, areas, where=where)


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    path, _ = newest_release()
    attachment = govuk.find_attachment(govuk.attachments(path), title_startswith=FILE_TITLE)
    source = http.download(attachment.url, workdir / attachment.filename, headers=http.BROWSER_HEADERS)
    target = workdir / f"{TABLE}.csv"
    with source.open(newline="", encoding="utf-8-sig") as raw, target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(rows(raw))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
