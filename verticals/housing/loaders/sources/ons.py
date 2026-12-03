"""Finding the newest ONS dataset file.

Every ONS dataset page has a JSON twin at `<page>/data`. The landing JSON lists editions in
`datasets` (newest first, or a single `current`) and gives `description.releaseDate`. Each edition's
own `/data` JSON gives `downloads[].file`, served from `https://www.ons.gov.uk/file?uri=<edition>/<file>`.
File names change between releases, so the walk is needed. An edition's own `releaseDate` is
unreliable; the landing page's is used. Dates are UTC, so a 9:30am BST release reads as 23:00 the
day before, which is why the date is converted to the UK calendar day.
"""

from __future__ import annotations

import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from loaders import checks, sheets
from loaders.sources import http

BASE = "https://www.ons.gov.uk"
PAUSE = 3.0
UK = ZoneInfo("Europe/London")


def _get(path: str) -> dict:
    return http.get_json(f"{BASE}{path}/data", pause=PAUSE)


def _release_date(landing: dict, dataset_path: str) -> str:
    stamp = landing.get("description", {}).get("releaseDate")
    if not stamp:
        raise LookupError(f"{dataset_path} landing page has no description.releaseDate")
    return datetime.fromisoformat(stamp).astimezone(UK).date().isoformat()


def release_date(dataset_path: str) -> str:
    """UK calendar date (YYYY-MM-DD) of the dataset's latest release, from the landing page."""
    return _release_date(_get(dataset_path), dataset_path)


def _edition_date(edition_uri: str) -> str | None:
    """The date in an edition slug such as `18november2026`, or None for slugs like `current`."""
    slug = edition_uri.rstrip("/").rsplit("/", 1)[-1]
    if not re.fullmatch(r"\d{1,2}[a-z]+\d{4}", slug):
        return None
    return datetime.strptime(slug, "%d%B%Y").date().isoformat()


def current_file_url(dataset_path: str, *, suffix: str = ".xlsx") -> str:
    """Download URL of the single file ending `suffix` in the newest edition.

    Raises if the edition slug carries a date that disagrees with the landing release date.
    Pauses after its last JSON call too, so the file download that follows cannot hit the rate limit.
    """
    landing = _get(dataset_path)
    editions = landing.get("datasets", [])
    if not editions:
        raise LookupError(f"{dataset_path} lists no editions")
    edition = editions[0]["uri"]
    released = _release_date(landing, dataset_path)
    dated = _edition_date(edition)
    if dated is not None and dated != released:
        raise LookupError(f"newest edition {edition} is dated {dated} but the landing page says {released}")
    return edition_file_url(edition, suffix=suffix)


def edition_uris(dataset_path: str) -> list[str]:
    """Every edition's path under the dataset, in the order the landing page lists them (newest first)."""
    editions = _get(dataset_path).get("datasets", [])
    if not editions:
        raise LookupError(f"{dataset_path} lists no editions")
    return [e["uri"] for e in editions]


def newest_edition(dataset_path: str, *, slug: str) -> str:
    """The edition whose slug fully matches the regex `slug`, taking the highest `int(group 1)`.

    The landing page's order is not relied on. LookupError if no edition matches.
    """
    best = None
    for uri in edition_uris(dataset_path):
        match = re.fullmatch(slug, uri.rstrip("/").rsplit("/", 1)[-1])
        if match and (best is None or int(match.group(1)) > best[0]):
            best = (int(match.group(1)), uri)
    if best is None:
        raise LookupError(f"{dataset_path} has no edition with a slug matching {slug!r}")
    return best[1]


def editions_with_file(dataset_path: str, *, file: str) -> list[tuple[str, str, str]]:
    """(edition uri, file name, edition release date) for editions whose single download fully matches regex `file`.

    The release date is the edition's own, as a UK calendar day, so a file repeated across editions can be
    resolved to the later one. Editions with several downloads, or none matching, are skipped. Landing order.
    """
    found = []
    for uri in edition_uris(dataset_path):
        edition = _get(uri)
        files = [d["file"] for d in edition.get("downloads", [])]
        if len(files) == 1 and re.fullmatch(file, files[0]):
            found.append((uri, files[0], _release_date(edition, uri)))
    return found


def edition_file_url(edition_uri: str, *, suffix: str = ".xlsx") -> str:
    """Download URL of the single file ending `suffix` in one edition, with a pause after the JSON call."""
    files = [d["file"] for d in _get(edition_uri).get("downloads", []) if d["file"].lower().endswith(suffix)]
    time.sleep(PAUSE)
    if len(files) != 1:
        raise LookupError(f"expected one {suffix} file in {edition_uri}, found {files}")
    return f"{BASE}/file?uri={edition_uri}/{files[0]}"


EXCEL_EPOCH = date(1899, 12, 30)


def raw_name(header: str) -> str:
    """A raw column name: the sheet's header lower-cased, runs of other characters as one underscore."""
    return re.sub(r"[^a-z0-9]+", "_", sheets.clean(header).lower()).strip("_")


def month_text(value, *, where: str) -> str:
    """`YYYY-MM-01` for a `Time period` cell, whether it arrives as a date or an Excel serial number.

    Raises, naming `where`, for anything else or for a day that is not the first of a month.
    """
    if isinstance(value, datetime):
        day = value.date()
    elif isinstance(value, date):
        day = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if value != int(value):
            raise ValueError(f"{where}: date serial {value!r} is not a whole number of days")
        day = EXCEL_EPOCH + timedelta(days=int(value))
    else:
        raise ValueError(f"{where}: expected a date in the Time period column, found {value!r}")
    if day.day != 1:
        raise ValueError(f"{where}: {day.isoformat()} is not the first of a month")
    return day.isoformat()


def read_table_one(file: Path, header: list[str], *, sheet: str = "Table 1") -> tuple[list[str], list[list[str]]]:
    """The tidy `Table 1` of an ONS price workbook as (raw column names, text rows).

    Row 3 is the header and data starts on row 4. Every header cell is checked against `header`, and the
    cell after the last one must be empty, so a moved or added column raises instead of loading
    misaligned. The first column is the month; every other cell is cleaned (missing markers become empty).
    """
    rows = sheets.read_sheet(file, sheet)
    for col, text in enumerate(header):
        sheets.expect(rows, 2, col, text, where=sheet)
    sheets.expect(rows, 2, len(header), "", where=sheet)
    columns = [raw_name(h) for h in header]
    if len(set(columns)) != len(columns):
        raise ValueError(f"{sheet}: two headers give the same raw column name")
    data = []
    for number, raw in enumerate(rows[3:], start=4):
        if any(sheets.clean(c) for c in raw[len(header):]):
            raise ValueError(f"{sheet} row {number}: a value beyond the {len(header)} header columns; the layout has moved")
        cells = list(raw) + [""] * (len(header) - len(raw))
        if not any(sheets.clean(c) for c in cells):
            continue
        month = month_text(cells[0], where=f"{sheet} A{number}")
        data.append([month] + [sheets.clean(c) for c in cells[1 : len(header)]])
    if not data:
        raise ValueError(f"{sheet}: no data rows below the header")
    check_unique(data)
    return columns, data


def _index(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def _label(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}-01"


def check_unique(rows: list[list[str]]) -> None:
    """Raise on the first repeated (month, area code, area name); rows with no code differ by name."""
    checks.check_unique(rows, key=[0, 1, 2], label="month, area code, area name")


def check_window(rows: list[list[str]], *, released: str, first: str | None = None,
                 count: int | None = None, max_age_months: int = 3) -> None:
    """Check the months in the data are consecutive, the right span, and not older than the release.

    `first` is the month the series must start at and `count` the exact number of months, when the
    dataset has a fixed start or window. The newest month must be within `max_age_months` of the
    release date `released` (YYYY-MM-DD), so an old file under a new release date stops the load.
    """
    checks.check_periods(
        [_index(r[0]) for r in rows], noun="month", show=_label,
        first=_index(first) if first is not None else None, count=count,
        newest_floor=_index(released) - max_age_months, release=released, tolerance=f"{max_age_months} months")
