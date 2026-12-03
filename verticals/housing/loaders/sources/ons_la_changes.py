"""ONS Code History Database: which local authority district codes replaced which.

Many long-running statistics still use codes of districts that have been abolished and merged
(Somerset, North Yorkshire, Cumberland and others). This loads the predecessor to successor links
so dbt can roll an old code into the current authority.

Source, checked 26 November 2026: the "Code History Database (CHD)" on the ONS Open Geography
Portal (owner ONSGeography_data). No separate local authority changes table exists on the portal
as a download, so the CHD is the lookup. Each edition is an ArcGIS item of type "CSV Collection"
titled "Code History Database (June 2026) for the UK" (older ones may end "(V2)"). The newest
edition is found through the ArcGIS search API, as in nspl.py. The zip holds:

  Changes.csv                  one row per predecessor to successor link, every geography type
  ChangeHistory.csv            one row per code with its dates and status (not used)
  Equivalents.csv              codes across coding systems (not used)
  Code_History_Database_*.accdb, *_User_Guide.docx   the Access database and its guide (not used)

Changes.csv is UTF-8 with a few stray Windows-1252 bytes (non-breaking spaces in Welsh parish
names), so each line is decoded on its own. Columns:

  GEOGCD, GEOGNM, GEOGNMW      the new (successor) code, English name, Welsh name
  GEOGCD_P, GEOGNM_P, GEOGNMW_P  the previous (predecessor) code and names
  SI_ID, SI_TITLE              the statutory instrument, or "GSS re-coding strategy" (2009
                               re-coding of the old four-character codes), or "Name Change"
  OPER_DATE                    when the new code came into use, "dd/mm/yyyy hh:mm"
  ENTITYCD                     the geography type of the new code (first three characters of GEOGCD)
  YEAR                         year of OPER_DATE

ENTITYCD codes used here: E06 unitary authorities, E07 non-metropolitan districts, E08
metropolitan districts, E09 London boroughs, W06 Welsh unitary authorities. Rows with any other
type (wards, parishes, health areas and so on) are dropped.

Which rows are kept: the five types above, with both codes present and different, and not a
"Name Change" row with the same code on both sides (Shepway to Folkestone and Hythe), which says
nothing about which authority an area belongs to. A "Name Change" row with different codes is kept
in case it is the only record of a re-coding; if the same (old, new) pair also has another row,
one copy is kept and the row that is not a name change is preferred. A re-coding to a new code
for the same area (a boundary tweak, such as Barnsley and Sheffield in 2025) is a real link and is
kept. Rows with a blank new or old code are dropped (a county with no recorded successor; a code
with no predecessor), except that a blank successor on a district-shaped old code raises. A split (one old code, several new codes) is loaded as one row per new code.

Output columns, all strings: old_code, old_name, new_code, new_name, effective_date (YYYY-MM-DD,
empty if the source gives none).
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
MEMBER = "Changes.csv"

_TITLE = re.compile(r"^Code History Database \((\w+ \d{4})\) for the UK(?: \(V\d+\))?$")
LAD_ENTITIES = {"E06", "E07", "E08", "E09", "W06"}
HEADER = ["GEOGCD", "GEOGNM", "GEOGNMW", "GEOGCD_P", "GEOGNM_P", "GEOGNMW_P",
          "SI_ID", "SI_TITLE", "OPER_DATE", "ENTITYCD", "YEAR"]
COLUMNS = [("old_code", "STRING"), ("old_name", "STRING"), ("new_code", "STRING"),
           ("new_name", "STRING"), ("effective_date", "STRING")]

# Authorities created from districts since 2019 and how many predecessor codes each has in the
# June 2026 edition. Fewer than this means part of a merger has been lost.
KNOWN_SUCCESSORS = {
    "E06000059": 5,  # Dorset
    "E06000060": 4,  # Buckinghamshire
    "E06000061": 4,  # North Northamptonshire
    "E06000062": 3,  # West Northamptonshire
    "E06000063": 3,  # Cumberland
    "E06000064": 3,  # Westmorland and Furness
    "E06000065": 7,  # North Yorkshire
    "E06000066": 4,  # Somerset
}
MAX_STALE_MONTHS = 12


def pick_latest(results: list[dict]) -> tuple[str, str]:
    """Return (item id, edition) for the newest download among search results.

    A title whose date does not parse is skipped, not fatal.
    """
    editions = []
    for item in results:
        match = _TITLE.match(item.get("title", ""))
        if match and item.get("type") == "CSV Collection":
            try:
                when = datetime.strptime(match.group(1), "%B %Y")
            except ValueError:
                continue
            editions.append((when, item.get("modified", 0), item["id"], match.group(1)))
    if not editions:
        raise LookupError("no Code History Database download found on the ONS portal")
    _, _, item_id, edition = max(editions)
    return item_id, edition


def latest_item() -> tuple[str, str]:
    response = requests.get(SEARCH_URL, timeout=http.TIMEOUT, params={
        "q": f'title:"Code History Database" AND owner:{OWNER}',
        "sortField": "modified", "sortOrder": "desc", "num": 50, "f": "json",
    })
    response.raise_for_status()
    return pick_latest(response.json().get("results", []))


def decode_lines(lines) -> list[str]:
    """Decode each line as UTF-8, falling back to Windows-1252 for the odd stray byte."""
    out = []
    for line in lines:
        try:
            out.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            out.append(line.decode("cp1252", errors="replace"))
    return out


def _date(text: str, row: list[str]) -> str:
    if not text.strip():
        return ""
    try:
        return datetime.strptime(text.strip(), "%d/%m/%Y %H:%M").date().isoformat()
    except ValueError:
        raise ValueError(f"{MEMBER}: unreadable OPER_DATE {text!r} on row {row[0]} / {row[3]}") from None


def read_changes(lines) -> tuple[list[list[str]], str]:
    """Return (district code changes, newest change date in the whole file as YYYY-MM-DD).

    Every row is checked for width. The newest date covers all geography types, so it says how
    current the file is even though district changes are rare.
    """
    reader = csv.reader(lines)
    header = [name.strip().lstrip("﻿") for name in next(reader, [])]
    for name in HEADER:
        if name not in header:
            raise ValueError(f"{MEMBER}: expected column {name} in the header, found {header}")
    where = {name: header.index(name) for name in HEADER}
    links: dict[tuple[str, str], tuple[list[str], bool]] = {}
    newest = ""
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"{MEMBER}: line {reader.line_num} has {len(row)} cells, the header has {len(header)}")
        cell = {name: row[i].strip() for name, i in where.items()}
        stamp = _date(cell["OPER_DATE"], [cell["GEOGCD"], "", "", cell["GEOGCD_P"]])
        newest = max(newest, stamp)
        new, old = cell["GEOGCD"], cell["GEOGCD_P"]
        if old and not new and old[:3] in LAD_ENTITIES:
            raise ValueError(f"{MEMBER}: district code {old} on line {reader.line_num} has no successor code")
        if cell["ENTITYCD"] not in LAD_ENTITIES:
            continue
        if not new or not old or new == old:
            continue
        name_change = cell["SI_TITLE"].startswith("Name Change")
        link = [old, cell["GEOGNM_P"], new, cell["GEOGNM"], stamp]
        if (old, new) in links:
            kept_name_change = links[(old, new)][1]
            if not name_change and not kept_name_change:
                raise ValueError(f"{MEMBER}: repeated link (old code, new code): {(old, new)}")
            if kept_name_change and not name_change:
                links[(old, new)] = (link, False)
            continue
        links[(old, new)] = (link, name_change)
    if not newest:
        raise ValueError(f"no dates found in {MEMBER}")
    return sorted((link for link, _ in links.values()), key=lambda r: (r[4], r[2], r[0])), newest


def check_fresh(newest: str, edition: str) -> None:
    """Raise if the newest change in the file is over a year older than the edition claims."""
    edition_month = datetime.strptime(edition, "%B %Y")
    newest_month = datetime.strptime(newest, "%Y-%m-%d")
    gap = (edition_month.year - newest_month.year) * 12 + edition_month.month - newest_month.month
    if gap > MAX_STALE_MONTHS:
        raise ValueError(f"newest change in {MEMBER} is {newest}, over {MAX_STALE_MONTHS} months before the {edition} edition")


def check_known_mergers(rows: list[list[str]]) -> None:
    """Raise if any recent merger has fewer predecessor codes than expected (a sign the layout moved)."""
    found: dict[str, int] = {}
    for row in rows:
        found[row[2]] = found.get(row[2], 0) + 1
    short = [f"{code} has {found.get(code, 0)} of {need}" for code, need in KNOWN_SUCCESSORS.items()
             if found.get(code, 0) < need]
    if short:
        raise ValueError(f"too few predecessors for recent mergers: {'; '.join(short)}; the Code History Database layout may have changed")


def check_no_cycles(rows: list[list[str]]) -> None:
    """Raise if following old code to new code ever comes back to a code already visited."""
    successors: dict[str, list[str]] = {}
    for row in rows:
        successors.setdefault(row[0], []).append(row[2])
    done: set[str] = set()
    for start in successors:
        stack = [(start, iter(successors.get(start, [])))]
        on_path = {start}
        while stack:
            code, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                on_path.discard(code)
                done.add(code)
            elif child in on_path:
                raise ValueError(f"code links form a cycle through {child}")
            elif child not in done:
                on_path.add(child)
                stack.append((child, iter(successors.get(child, []))))


def edition() -> str:
    return latest_item()[1]


def load(client, workdir: Path) -> dict[str, int]:
    item_id, edition_label = latest_item()
    archive = http.download(DOWNLOAD_URL.format(item_id=item_id), workdir / "chd.zip")
    with zipfile.ZipFile(archive) as z:
        if MEMBER not in z.namelist():
            raise LookupError(f"{MEMBER} not found in the Code History Database zip: {z.namelist()}")
        with z.open(MEMBER) as raw:
            rows, newest = read_changes(decode_lines(raw))
    check_fresh(newest, edition_label)
    check_known_mergers(rows)
    check_no_cycles(rows)

    out = workdir / "local_authority_changes.csv"
    with out.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)
    return {"local_authority_changes": replace_table(client, "local_authority_changes", out, COLUMNS)}
