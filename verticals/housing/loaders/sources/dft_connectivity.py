"""Department for Transport transport connectivity metric 2025: scores by neighbourhood (LSOA), England and Wales.

DfT publishes one workbook on the gov.uk page `PAGE`, found through the content API by the start of its attachment
title (`Connectivity metrics`, the 2025 file is titled "Connectivity metrics 2025"). The asset URL carries a media id,
so it is read afresh each run. The workbook is ODS with five sheets (`Metadata`, `OA`, `LSOA`, `LAD`, `RGN`); only
`LSOA` is read. The `LAD` and `RGN` sheets carry names without codes, and the `OA` sheet writes one header with an
ampersand (`Leisure & Community (walking)`), so it is not used.

`LSOA` sheet: row 1 a title, row 2 "Source: Department for Transport connectivity metric 2025", the header on row 3
(`LSOA21CD` then 35 score columns), data from row 4, no footer. Every score is a number from 0 to 100, "where 100
represents the highest level of connectivity". The columns are one per journey purpose and mode: employment,
education, healthcare, leisure and community, shopping, residential and overall, each for walking, cycling, public
transport, driving and all modes together, plus a single `Overall`. Each header is mapped to a (purpose, mode) pair
in `HEADERS` explicitly, in file order; the public transport block says `Business` where every other block says
`Employment`, and it is mapped to `employment`. A renamed, moved or extra header stops the load, naming the cell.

The table is long: `lsoa_code, purpose, mode, score`, scores as published. The file must hold exactly the 33,755
English and 1,917 Welsh 2021 neighbourhoods, each once (35,672 areas, so 1,248,520 rows).

From the `Metadata` sheet: time period "Q4 (October to December 2024)"; "Experimental Statistics"; "Scores should
be interpreted relative to other areas" and "Different transport modes should not be directly compared". It also
defines deciles, but the file has no decile columns. There is one edition so far ("next update: TBD").

Licence: the file's metadata says "license: TBA" and "attribution: Department for Transport UK". The publication
page states no licence of its own; its footer reads "All content is available under the Open Government Licence
v3.0, except where otherwise stated". The source is kept under that GOV.UK default (project decision, 28 November
2026).

Edition label: the attachment title and the page's last-updated date (`Connectivity metrics 2025, 2025-09-29`).
"""

from __future__ import annotations

import csv
from collections.abc import Mapping
from pathlib import Path

from loaders import checks, sheets
from loaders.bq import replace_table
from loaders.sources import govuk, http

TABLE = "transport_connectivity"
PAGE = "government/publications/transport-connectivity-metric"
TITLE = "Connectivity metrics"
SHEET = "LSOA"
HEADER_ROW = 2  # row 3, counted from zero
KEY = "LSOA21CD"
AREAS = dict(checks.LSOA_2021)

_PURPOSES = [
    ("Employment", "employment"), ("Education", "education"), ("Healthcare", "healthcare"),
    ("Leisure and Community", "leisure_and_community"), ("Shopping", "shopping"), ("Residential", "residential"),
    ("Overall", "overall"),
]


def _block(mode: str, label: str, *, first: str = "Employment") -> dict[str, tuple[str, str]]:
    """The seven headers of one mode, in file order; `first` is the published word for the employment column."""
    return {f"{first if purpose == 'employment' else word} ({label})": (purpose, mode) for word, purpose in _PURPOSES}


HEADERS: dict[str, tuple[str, str]] = {
    **_block("walking", "walking"),
    **_block("cycling", "cycling"),
    **_block("public_transport", "public transport", first="Business"),
    **_block("driving", "driving"),
    **{h: v for h, v in _block("overall", "overall").items() if h != "Overall (overall)"},
    "Overall": ("overall", "overall"),
}
if len(HEADERS) != 35 or len(set(HEADERS.values())) != 35:
    raise ValueError("HEADERS must map 35 published headers to 35 different (purpose, mode) pairs")

COLUMNS = ["lsoa_code", "purpose", "mode", "score"]
SCHEMA = [("lsoa_code", "STRING"), ("purpose", "STRING"), ("mode", "STRING"), ("score", "FLOAT64")]
_HEADER = [KEY, *HEADERS]
_PAIRS = list(HEADERS.values())


def read(file: Path, *, areas: Mapping[str, int] | None = None) -> list[list[str]]:
    """Long rows (code, purpose, mode, score) from the LSOA sheet, header and area counts checked."""
    areas = AREAS if areas is None else areas
    rows = sheets.read_sheet(file, SHEET)
    for col, text in enumerate(_HEADER):
        sheets.expect(rows, HEADER_ROW, col, text, where=SHEET)
    sheets.expect(rows, HEADER_ROW, len(_HEADER), "", where=SHEET)
    width = len(_HEADER)
    codes: set[str] = set()
    out: list[list[str]] = []
    for r, raw in enumerate(rows[HEADER_ROW + 1:], start=HEADER_ROW + 1):
        cells = [sheets.clean(c) for c in raw] + [""] * (width - len(raw))
        if not any(cells):
            continue
        if any(cells[width:]):
            raise ValueError(f"{SHEET} row {r + 1}: a value beyond the {width} header columns; the layout has moved")
        code = cells[0]
        if code in codes:
            raise ValueError(f"{SHEET}: repeated neighbourhood code {code}")
        codes.add(code)
        for col in range(1, width):
            score = checks.number(cells[col], where=f"{SHEET} {sheets.cell_ref(r, col)} ({code}): {_HEADER[col]}")
            out.append([code, *_PAIRS[col - 1], score])
    checks.check_area_counts(codes, areas, where=SHEET)
    return out


def edition() -> str:
    attachment = govuk.find_attachment(govuk.attachments(PAGE), title_startswith=TITLE)
    return f"{attachment.title}, {govuk.updated_at(PAGE)}"


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    attachment = govuk.find_attachment(govuk.attachments(PAGE), title_startswith=TITLE)
    source = http.download(attachment.url, workdir / attachment.filename, headers=http.BROWSER_HEADERS)
    target = workdir / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(read(source))
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
