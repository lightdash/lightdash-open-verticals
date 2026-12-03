"""Every "Launch HN" post on Hacker News, from the HN Algolia search API.

YC companies get one Launch HN post each, pinned near the top of Hacker News's front page for a while. The title
names the company and, since about 2019, its batch: `Launch HN: Onlook (YC W25) – An open-source tool for designers`.
Points and comments are how readers received it.

The search API (https://hn.algolia.com/api) returns at most 1,000 posts per query, so the loader walks back in
time: each page asks for posts older than the oldest one it has. Only posts whose title starts with "Launch HN" are
kept; others that mention it ("Ask HN: Is Launch HN only for YC?") are dropped.

Raw columns: `object_id, title, url, author, points, num_comments, created_at`, as Algolia returns them.

Edition: the newest post's id, so a load happens whenever a new launch appears.

Guards: at least `MINIMUM_ROWS` posts and no post id twice.

Licence: Hacker News content, read through the public API.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique

URL = "https://hn.algolia.com/api/v1/search_by_date"
TABLE = "hn_launches"
SCHEMA: Schema = [
    ("object_id", "STRING"), ("title", "STRING"), ("url", "STRING"), ("author", "STRING"),
    ("points", "INT64"), ("num_comments", "INT64"), ("created_at", "TIMESTAMP"),
]
LAUNCH = re.compile(r"^\s*Launch\s+HN\b", re.IGNORECASE)
PAGE_SIZE = 1000
MAX_PAGES = 50
MINIMUM_ROWS = 1000
TIMEOUT = 60


def _page(before: int | None) -> list[dict]:
    params = {"query": '"Launch HN"', "tags": "story", "hitsPerPage": PAGE_SIZE, "restrictSearchableAttributes": "title"}
    if before is not None:
        params["numericFilters"] = f"created_at_i<{before}"
    response = requests.get(URL, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()["hits"]


def fetch(page=_page) -> list[dict]:
    """Every matching post, newest first, walking back one page at a time."""
    hits: list[dict] = []
    before = None
    for _ in range(MAX_PAGES):
        batch = page(before)
        if not batch:
            return hits
        hits.extend(batch)
        oldest = min(h["created_at_i"] for h in batch)
        if before is not None and oldest >= before:
            raise ValueError("search did not move back in time; stopping")
        before = oldest
        if len(batch) < PAGE_SIZE:
            return hits
    raise ValueError(f"more than {MAX_PAGES} pages of results; raise MAX_PAGES if that is real")


def parse(hits: list[dict]) -> list[list[str]]:
    rows = []
    for hit in hits:
        title = (hit.get("title") or "").strip()
        if not LAUNCH.match(title):
            continue
        rows.append([
            str(hit["objectID"]), title, (hit.get("url") or "").strip(), (hit.get("author") or "").strip(),
            str(hit.get("points") or 0), str(hit.get("num_comments") or 0), hit["created_at"],
        ])
    return rows


def edition() -> str:
    newest = _page(None)
    return f"{newest[0]['objectID']}" if newest else ""


def load(client, workdir: Path) -> dict[str, int]:
    rows = parse(fetch())
    if len(rows) < MINIMUM_ROWS:
        raise ValueError(f"only {len(rows)} Launch HN posts, expected at least {MINIMUM_ROWS}")
    check_unique(rows, key=(0,), label="post id")
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
