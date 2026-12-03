"""ONS National Statistics Postcode Lookup: every UK postcode mapped to statistical areas.

ONS publishes a new ArcGIS item each quarter (February, May, August, November),
titled "National Statistics Postcode Lookup (August 2026)". The zip holds:

  Data/NSPL_<MON>_<YEAR>_UK.csv      one row per postcode, live and terminated
  Documents/LAD Local Authority District names and codes UK as at <mm_yy>.csv
  Documents/RGN Region names and codes EN as at <mm_yy>.csv
  Documents/LSOA (2021) names and codes EW as at 12_21.csv
  Documents/MSOA (2021) names and codes EW as at 12_21.csv

Code columns carry a boundary year that changes between editions (lad26cd,
rgn26cd), so the year is removed on load and dbt sees stable names (ladcd,
rgncd). The census areas are checked to still be the 2021 ones.

Northern Ireland ("BT") postcodes need a separate commercial licence and are
dropped before loading.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import datetime
from pathlib import Path

import requests

from loaders.bq import replace_table
from loaders.sources import http

SEARCH_URL = "https://www.arcgis.com/sharing/rest/search"
DOWNLOAD_URL = "https://www.arcgis.com/sharing/rest/content/items/{item_id}/data"
OWNER = "ONSGeography_data"

_TITLE = re.compile(r"^National Statistics Postcode Lookup \((\w+ \d{4})\)$")
_YEARED = re.compile(r"^([a-z]+)\d{2}(cd\d?|ind)$")
_CENSUS_COLUMNS = ("oa21cd", "lsoa21cd", "msoa21cd")

# table name -> start of the file name inside Documents/
NAMES_FILES = {
    "local_authority_names": "LAD Local Authority District names and codes",
    "region_names": "RGN Region names and codes",
    "lsoa_names": "LSOA (2021) names and codes EW",
    "msoa_names": "MSOA (2021) names and codes EW",
}
NAMES_SCHEMA = [("code", "STRING"), ("name", "STRING")]


def pick_latest(results: list[dict]) -> tuple[str, str]:
    """Return (item id, edition) for the newest download among search results."""
    editions = []
    for item in results:
        match = _TITLE.match(item.get("title", ""))
        if match and item.get("type") == "CSV Collection":
            editions.append((datetime.strptime(match.group(1), "%B %Y"), item["id"], match.group(1)))
    if not editions:
        raise LookupError("no National Statistics Postcode Lookup download found on the ONS portal")
    _, item_id, edition = max(editions)
    return item_id, edition


def latest_item() -> tuple[str, str]:
    response = requests.get(SEARCH_URL, timeout=http.TIMEOUT, params={
        "q": f'title:"National Statistics Postcode Lookup" AND owner:{OWNER}',
        "sortField": "modified", "sortOrder": "desc", "num": 50, "f": "json",
    })
    response.raise_for_status()
    return pick_latest(response.json().get("results", []))


def normalise_header(header: list[str]) -> list[str]:
    names = [_YEARED.sub(r"\1\2", name.strip().lower()) for name in header]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ValueError(f"postcode lookup columns collapse to the same name once years are removed: {repeated}")
    return names


def check_vintage(header: list[str]) -> None:
    missing = [column for column in _CENSUS_COLUMNS if column not in header]
    if missing:
        raise ValueError(f"postcode lookup no longer has census columns {missing}; the area vintage has changed")


def write_postcodes(source, target: Path) -> list[str]:
    """Copy postcode rows to `target` without the header or BT rows. Returns column names."""
    reader = csv.reader(source)
    header = [name.strip().lower() for name in next(reader)]
    check_vintage(header)
    with target.open("w", newline="") as handle:
        writer = csv.writer(handle)
        for row in reader:
            if not row[0].startswith("BT"):
                writer.writerow(row)
    return normalise_header(header)


def names_rows(text: str) -> list[tuple[str, str]]:
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))[1:]
    return [(row[0].strip(), row[1].strip()) for row in rows if row and row[0].strip()]


def edition() -> str:
    return latest_item()[1]


def _member(names: list[str], prefix: str) -> str:
    matches = [n for n in names if n.startswith(f"Documents/{prefix}") and n.endswith(".csv")]
    if len(matches) != 1:
        raise LookupError(f"expected one '{prefix}' file in the postcode lookup zip, found {len(matches)}")
    return matches[0]


def load(client, workdir: Path) -> dict[str, int]:
    item_id, _ = latest_item()
    archive = http.download(DOWNLOAD_URL.format(item_id=item_id), workdir / "nspl.zip")

    # Find and write out every file first. Nothing is replaced in the warehouse
    # until the whole edition is known to be present, so a renamed file cannot
    # leave new postcodes sitting beside old names.
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        mains = [n for n in names if re.fullmatch(r"Data/NSPL_[A-Z]{3}_\d{4}_UK\.csv", n)]
        if len(mains) != 1:
            raise LookupError(f"expected one postcode file in the lookup zip, found {len(mains)}")
        members = {table: _member(names, prefix) for table, prefix in NAMES_FILES.items()}

        postcodes = workdir / "nspl.csv"
        with z.open(mains[0]) as raw:
            columns = write_postcodes(io.TextIOWrapper(raw, encoding="utf-8", newline=""), postcodes)

        names_files = {}
        for table, member in members.items():
            out = workdir / f"{table}.csv"
            with out.open("w", newline="") as handle:
                csv.writer(handle).writerows(names_rows(z.read(member).decode("utf-8")))
            names_files[table] = out

    loaded = {"nspl": replace_table(client, "nspl", postcodes, [(c, "STRING") for c in columns])}
    for table, out in names_files.items():
        loaded[table] = replace_table(client, table, out, NAMES_SCHEMA)
    return loaded
