"""Finding the newest published files through the gov.uk content API.

`https://www.gov.uk/api/content/<path>` returns a collection's member publications in
`links.documents[]` (with `base_path`, `public_updated_at`, `withdrawn`) and a publication's
files in `details.attachments[]`. File attachments carry `title`, `filename` and `url`; HTML
attachments (the written summary pages) carry neither a filename nor an asset URL and are skipped.
The asset URL contains a media id that changes on every update, so it is read afresh each run.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from loaders.sources import http

API = "https://www.gov.uk/api/content/"
UK = ZoneInfo("Europe/London")


@dataclass(frozen=True)
class Attachment:
    title: str
    url: str
    filename: str


def _plain(text: str) -> str:
    """Lower case with runs of spaces collapsed, so titles that differ only in capitals or spacing match."""
    return " ".join(text.split()).casefold()


def _get(path: str) -> dict:
    return http.get_json(API + path.lstrip("/"))


def latest_release(collection_path: str, *, title_startswith: str | None = None) -> str:
    """Path (no leading slash) of the newest non-withdrawn document in a collection.

    "Newest" is the collection's own list order (gov.uk lists newest first), not `public_updated_at`:
    a correction to an old release bumps its update time but not its place. Pass `title_startswith`
    so guidance or methodology pages in the same collection cannot win. The match ignores capitals and
    repeated spaces, which vary in the publisher's older titles.
    """
    documents = _get(collection_path).get("links", {}).get("documents", [])
    for document in documents:
        if document.get("withdrawn"):
            continue
        if title_startswith is not None and not _plain(document.get("title", "")).startswith(_plain(title_startswith)):
            continue
        if "base_path" not in document:
            raise LookupError(f"a document in {collection_path} has no base_path")
        return document["base_path"].lstrip("/")
    raise LookupError(f"collection {collection_path} lists no document (title starting {title_startswith!r})")


def attachments(page_path: str) -> list[Attachment]:
    """The downloadable files on a publication page, in the order gov.uk lists them."""
    found = _get(page_path).get("details", {}).get("attachments", [])
    return [Attachment(a["title"], a["url"], a["filename"]) for a in found if a.get("filename") and a.get("url")]


def find_attachment(items: list[Attachment], *, title_startswith: str | None = None, filename: str | None = None) -> Attachment:
    """The one attachment matching every given condition; LookupError if none or several match."""
    if title_startswith is None and filename is None:
        raise ValueError("find_attachment needs at least one condition")
    matches = [
        a
        for a in items
        if (title_startswith is None or a.title.startswith(title_startswith)) and (filename is None or a.filename == filename)
    ]
    wanted = f"title starting {title_startswith!r}, filename {filename!r}"
    if not matches:
        raise LookupError(f"no attachment with {wanted}; found {[a.title for a in items]}")
    if len(matches) > 1:
        raise LookupError(f"{len(matches)} attachments with {wanted}: {[a.filename for a in matches]}")
    return matches[0]


def updated_at(page_path: str) -> str:
    """UK calendar date (YYYY-MM-DD) the page was last updated, used as an edition label."""
    page = _get(page_path)
    if "public_updated_at" not in page:
        raise LookupError(f"{page_path} has no public_updated_at")
    stamp = datetime.fromisoformat(page["public_updated_at"])
    return stamp.astimezone(UK).date().isoformat()


MONTHS = {
    name: number
    for number, names in enumerate(
        [("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",), ("jun", "june"),
         ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"), ("oct", "october"),
         ("nov", "november"), ("dec", "december")], start=1)
    for name in names
}
TITLE_DATE = re.compile(r"(\d{1,2}) ([A-Za-z]+) (\d{4})\s*$")


def _title_date(title: str) -> date | None:
    """The date ending a title ("31 Jan 2026", "30 Sept 2026", "31 October 2026"), or None if none parses."""
    match = TITLE_DATE.search(title)
    month = MONTHS.get(match.group(2).lower()) if match else None
    if month is None:
        return None
    try:
        return date(int(match.group(3)), month, int(match.group(1)))
    except ValueError:
        return None


def newest_dated_attachment(items: list[Attachment], *, title_startswith: str) -> tuple[Attachment, date]:
    """The attachment with the newest date ending its title, among those whose title starts `title_startswith`.

    For lists that are not in date order and write months inconsistently. Matching ignores capitals and
    repeated spaces. LookupError if no matching title ends in a date.
    """
    wanted = _plain(title_startswith)
    dated = [(a, d) for a in items if _plain(a.title).startswith(wanted) and (d := _title_date(a.title)) is not None]
    if not dated:
        raise LookupError(f"no attachment with title starting {title_startswith!r} ending in a date; found {[a.title for a in items]}")
    return max(dated, key=lambda pair: pair[1])
