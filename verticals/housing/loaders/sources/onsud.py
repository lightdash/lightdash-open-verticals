"""ONS UPRN Directory (ONSUD): every address point (UPRN) in Great Britain mapped to statistical areas.

ONS Geography publishes a new ArcGIS item every few weeks in principle, irregularly in practice (December 2025, then
September 2026), titled "ONS UPRN Directory (September 2026) (Epoch 128)"; editions before April 2024 have no
"(Epoch n)". The newest item is found by the same portal search as `nspl.py`, and its "User Guide" twin (same type,
separate item) is ignored. The edition label is the month and epoch, for example `September 2026 (Epoch 128)`.

The zip is about 1.2 GB and holds one CSV per former region plus Wales and Scotland,
`Data/ONSUD_E128_SEP_2026_<XX>.csv`, 10.9 GB unzipped, with names and codes lookups under `Documents/` and the user
guide. The ten England and Wales files (`REGIONS`) are each streamed from the zip straight into one trimmed CSV;
nothing is unzipped to disk and the zip is deleted once read. The Scotland file (`_SC`) is skipped: this project
covers England and Wales. Every one of the ten files must be present, and an unknown region code raises.

Each file is UTF-8 with a byte order mark, CRLF, the header on row 1, no footer, 30 columns. Code columns carry a
boundary year that changes between editions (`LAD26CD`, `WD26CD`); the year is removed as in `nspl.normalise_header`
and the stable names are checked exactly (`HEADER`). The census columns must still be the 2021 ones (`oa21cd`,
`lsoa21cd`, `msoa21cd`). Eight columns are kept (`COLUMNS`) as published: `PCDS` is empty for some UPRNs, grid
references sometimes have two decimals, and codes are never rewritten (ONSUD uses pseudo codes such as `W99999999`
for "not applicable"; in September 2026 they appear only in the dropped columns). The distinct neighbourhood codes
must be the full 2021 set (33,755 English, 1,917 Welsh).

ONSUD includes current and previous UPRNs, residential and not, so it is a lookup, not a count of homes.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode

from loaders import checks
from loaders.bq import replace_table
from loaders.sources import http, nspl

TABLE = "onsud"
REGIONS = ("EE", "EM", "LN", "NE", "NW", "SE", "SW", "WA", "WM", "YH")
SCOTLAND = "SC"
HEADER = [
    "uprn", "gridgb1e", "gridgb1n", "pcds", "ctycd", "cedcd", "ladcd", "wdcd", "parncpcd", "hlthcd", "ctrycd",
    "rgncd", "pconcd", "eercd", "ttwacd", "itlcd", "nparkcd", "oacd", "lsoacd", "msoacd", "wzcd", "sicblcd", "buacd",
    "buasdcd", "rucind", "oacind", "lepcd1", "lepcd2", "pfacd", "imdind",
]
COLUMNS = ["uprn", "gridgb1e", "gridgb1n", "pcds", "oacd", "lsoacd", "msoacd", "ladcd"]
_TYPES = {"uprn": "INT64", "gridgb1e": "FLOAT64", "gridgb1n": "FLOAT64"}
SCHEMA = [(c, _TYPES.get(c, "STRING")) for c in COLUMNS]
_INDEX = [HEADER.index(c) for c in COLUMNS]
_LSOA = COLUMNS.index("lsoacd")
_CENSUS_COLUMNS = ("oa21cd", "lsoa21cd", "msoa21cd")
_TITLE = re.compile(r"^ONS UPRN Directory \((\w+ \d{4})\)(?: \(Epoch (\d+)\))?$")
_MEMBER = re.compile(r"Data/ONSUD_E\d+_[A-Z]{3}_\d{4}_([A-Z]{2})\.csv")
SEARCH_PAUSE = 3
SEARCH_PAGE = 100  # the portal's largest page


def pick_latest(results: list[dict]) -> tuple[str, str]:
    """Return (item id, edition) for the newest download among search results: latest month, then highest epoch."""
    editions = []
    for item in results:
        match = _TITLE.match(item.get("title", ""))
        if match and item.get("type") == "CSV Collection":
            month, epoch = match.groups()
            label = f"{month} (Epoch {epoch})" if epoch else month
            editions.append((datetime.strptime(month, "%B %Y"), int(epoch or 0), item["id"], label))
    if not editions:
        raise LookupError("no ONS UPRN Directory download found on the ONS portal")
    *_, item_id, label = max(editions)
    return item_id, label


def latest_item() -> tuple[str, str]:
    """Search every page of portal results (118 items match; a page holds at most 100) and pick the newest."""
    results, start = [], 1
    while start > 0:
        query = urlencode({
            "q": f'title:"ONS UPRN Directory" AND owner:{nspl.OWNER}',
            "sortField": "modified", "sortOrder": "desc", "num": SEARCH_PAGE, "start": start, "f": "json",
        })
        found = http.get_json(f"{nspl.SEARCH_URL}?{query}", pause=SEARCH_PAUSE)
        results += found.get("results", [])
        following = found.get("nextStart", -1)
        start = following if following > start else -1
    return pick_latest(results)


def edition() -> str:
    return latest_item()[1]


def regional_members(names: Iterable[str]) -> dict[str, str]:
    """Region code to member name for the ten England and Wales files; Scotland is left out."""
    members = {}
    for name in names:
        match = _MEMBER.fullmatch(name)
        if not match:
            continue
        region = match.group(1)
        if region == SCOTLAND:
            continue
        if region not in REGIONS or region in members:
            raise LookupError(f"unexpected regional file {name!r} in the ONSUD zip")
        members[region] = name
    missing = [r for r in REGIONS if r not in members]
    if missing:
        raise LookupError(f"ONSUD zip is missing regional files {missing}")
    return members


def write_rows(lines: Iterable[str], writer, *, where: str) -> set[str]:
    """Write the kept columns of every row of one regional file; returns its distinct neighbourhood codes."""
    reader = csv.reader(lines)
    raw = [name.strip().lower() for name in next(reader, [])]
    missing = [c for c in _CENSUS_COLUMNS if c not in raw]
    if missing:
        raise ValueError(f"{where} no longer has census columns {missing}; the area vintage has changed")
    checks.check_header(nspl.normalise_header(raw), HEADER, where=where)
    lsoas: set[str] = set()
    width = len(HEADER)
    for row in reader:
        if not row:
            continue
        if len(row) != width:
            raise ValueError(f"{where} line {reader.line_num}: {len(row)} cells, the header has {width}")
        kept = [row[i] for i in _INDEX]
        lsoas.add(kept[_LSOA])
        writer.writerow(kept)
    return lsoas


def check_neighbourhoods(codes: Iterable[str]) -> None:
    checks.check_area_counts(codes, checks.LSOA_2021, where="ONSUD neighbourhoods")


def load(client, workdir: Path) -> dict[str, int]:
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    item_id, _ = latest_item()
    source = http.download(nspl.DOWNLOAD_URL.format(item_id=item_id), workdir / "onsud.zip")
    target = workdir / f"{TABLE}.csv"
    lsoas: set[str] = set()
    try:
        with zipfile.ZipFile(source) as archive:
            members = regional_members(archive.namelist())
            with target.open("w", newline="", encoding="utf-8") as out:
                writer = csv.writer(out)
                for region in REGIONS:
                    name = members[region]
                    with archive.open(name) as raw:
                        lines = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                        lsoas |= write_rows(lines, writer, where=name.split("/")[-1])
    finally:
        source.unlink(missing_ok=True)
    check_neighbourhoods(lsoas)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
