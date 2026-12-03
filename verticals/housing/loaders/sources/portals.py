"""Finding files on the two open data portals the Scottish and Northern Irish sources are published through.

data.gov.scot (the Scottish Government's portal, which replaced statistics.gov.scot in 2026) gives each dataset a page
at `https://data.gov.scot/dataset/<slug>`. The page links one CSV as `/dataset/<slug>/resource/<id>/download`, which
redirects to a short-lived signed address, and shows `Date updated <d Mon YYYY>`, used as the edition.

Open Data NI files are listed through data.gov.uk's CKAN API (`package_show`), which names each file ("New dwelling
completions by LGD") and gives its address on `admin.opendatani.gov.uk` and the time it was last changed. Open Data NI
refuses the default python-requests User-Agent (HTTP 403), so a browser-like one is sent.
"""

from __future__ import annotations

import re
from datetime import datetime

import requests

from loaders.sources.http import BROWSER_HEADERS, TIMEOUT

SCOT = "https://data.gov.scot"
CKAN = "https://data.gov.uk/api/action/package_show"


def scot_page(slug: str) -> str:
    response = requests.get(f"{SCOT}/dataset/{slug}", headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.text


def scot_download_url(page: str, slug: str) -> str:
    """The one CSV download link on a data.gov.scot dataset page; raises if there is none or more than one."""
    links = sorted(set(re.findall(rf'href="(/dataset/{re.escape(slug)}/resource/[0-9a-f-]+/download)"', page)))
    if len(links) != 1:
        raise ValueError(f"data.gov.scot {slug}: expected one download link, found {len(links)}")
    return SCOT + links[0]


def scot_updated(page: str, slug: str) -> str:
    """The page's `Date updated` as an ISO date."""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
    match = re.search(r"Date updated (\d{1,2} [A-Z][a-z]{2,8} \d{4})", text)
    if not match:
        raise ValueError(f"data.gov.scot {slug}: no 'Date updated' on the dataset page")
    day = match.group(1)
    for layout in ("%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(day.replace("Sept ", "Sep "), layout).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"data.gov.scot {slug}: cannot read the date {day!r}")


def ckan_resources(package: str) -> list[dict]:
    """The files of a data.gov.uk dataset, each with `name`, `url` and `last_modified`."""
    response = requests.get(CKAN, params={"id": package}, timeout=TIMEOUT)
    response.raise_for_status()
    body = response.json()
    if not body.get("success"):
        raise ValueError(f"data.gov.uk {package}: {body.get('error')}")
    return [{"name": " ".join((r.get("name") or "").split()), "url": r["url"],
             "last_modified": r.get("last_modified") or r.get("created") or ""} for r in body["result"]["resources"]]


def ckan_pick(resources: list[dict], name: str, *, package: str) -> dict:
    """The one file whose name is `name` exactly (spacing normalised, case ignored)."""
    found = [r for r in resources if r["name"].lower() == name.lower()]
    if len(found) != 1:
        raise ValueError(f"data.gov.uk {package}: expected one file named {name!r}, found {len(found)}")
    return found[0]


def get_text(url: str) -> str:
    """A CSV's text, sent with a browser User-Agent; a leading byte order mark is dropped."""
    response = requests.get(url, headers=BROWSER_HEADERS, timeout=TIMEOUT)
    response.raise_for_status()
    return response.content.decode("utf-8-sig")
