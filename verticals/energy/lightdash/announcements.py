"""Make the project's homepage announcements match announcements.yml.

Announcements are stored by the Lightdash server, not uploaded with the homepage, so this sets them through the API:
it creates and publishes each entry that is missing, updates one whose body or category changed (matched on title),
and deletes any announcement whose title is not in the file. Needs Admin on the project (the Admin workflow's token).

Usage: python3 announcements.py <project uuid>         make the feed match the file
       python3 announcements.py --check                 only check the file
(LIGHTDASH_URL and LIGHTDASH_API_KEY in the environment)
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
FILE = HERE / "announcements.yml"
CATEGORIES = {"launch", "update", "heads_up"}
BODY_MAX = 8000


def authorization(token: str) -> str:
    """Service account tokens (ldsvc_) are Bearer tokens; personal access tokens use ApiKey."""
    return f"Bearer {token}" if token.startswith("ldsvc_") else f"ApiKey {token}"


def read() -> list[dict]:
    entries = yaml.safe_load(FILE.read_text()) or []
    titles = set()
    for entry in entries:
        title, body, category = entry.get("title", ""), entry.get("body", ""), entry.get("category")
        if not title.strip() or not body.strip():
            raise ValueError(f"every announcement needs a title and a body: {entry!r}")
        if category not in CATEGORIES:
            raise ValueError(f"{title}: category must be one of {sorted(CATEGORIES)}")
        if len(body) > BODY_MAX:
            raise ValueError(f"{title}: body is over {BODY_MAX} characters")
        if title in titles:
            raise ValueError(f"{title}: listed twice")
        titles.add(title)
    return entries


def call(method: str, path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        os.environ["LIGHTDASH_URL"].rstrip("/") + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": authorization(os.environ["LIGHTDASH_API_KEY"]), "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read() or b"{}")


def sync(project: str) -> None:
    wanted = {e["title"]: e for e in read()}
    base = f"/api/v1/projects/{project}/announcements"
    current = call("GET", f"{base}?pageSize=100&includeUnpublished=true")["results"]["items"]
    for item in current:
        entry = wanted.pop(item["title"], None)
        if entry is None:
            call("DELETE", f"{base}/{item['announcementUuid']}")
            print(f"deleted: {item['title']}")
        elif (item["body"], item["category"], item["published"]) != (entry["body"], entry["category"], True):
            change = {"body": entry["body"], "category": entry["category"]}
            if not item["published"]:
                change["publishNow"] = True
            call("PATCH", f"{base}/{item['announcementUuid']}", change)
            print(f"updated: {item['title']}")
        else:
            print(f"unchanged: {item['title']}")
    for title, entry in wanted.items():
        call("POST", base, {"title": title, "body": entry["body"], "category": entry["category"], "publishNow": True})
        print(f"created: {title}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        print(f"{len(read())} announcement(s) OK")
    elif len(sys.argv) == 2:
        sync(sys.argv[1])
    else:
        sys.exit(__doc__)
