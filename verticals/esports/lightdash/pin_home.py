"""Pin dashboards to the project's homepage, in the order given.

    python3 lightdash/pin_home.py <dashboard-slug> [<dashboard-slug> ...]

Content as code has no field for pinning, so this runs after `lightdash upload`
(see `make upload`). It reads LIGHTDASH_URL, LIGHTDASH_API_KEY and
LIGHTDASH_PROJECT, pins each named dashboard that is not pinned yet (the API
toggles, so a pinned one is left alone), then sets the pinned order. Charts here
belong to dashboards, and Lightdash pins only charts saved to a space, so only
dashboards are pinned.

It never fails the run: a missing variable, an unknown slug or a refused request
(a token without permission to manage pinned items) is printed as a warning.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request


def auth_header(token: str) -> str:
    """Service account tokens (ldsvc_) are Bearer tokens; personal access tokens use ApiKey."""
    return f"Bearer {token}" if token.startswith("ldsvc_") else f"ApiKey {token}"


def call(method: str, path: str, body: dict | None = None) -> dict:
    url = os.environ["LIGHTDASH_URL"].rstrip("/") + path
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": auth_header(os.environ["LIGHTDASH_API_KEY"]),
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main(slugs: list[str]) -> None:
    missing = [v for v in ("LIGHTDASH_URL", "LIGHTDASH_API_KEY", "LIGHTDASH_PROJECT") if not os.environ.get(v)]
    if missing:
        print(f"pin_home: skipped, {', '.join(missing)} not set")
        return
    project = os.environ["LIGHTDASH_PROJECT"]
    try:
        dashboards = {d["slug"]: d for d in call("GET", f"/api/v1/projects/{project}/dashboards")["results"]}
        for slug in slugs:
            dashboard = dashboards.get(slug)
            if dashboard is None:
                print(f"pin_home: warning, no dashboard {slug!r} in the project")
            elif dashboard["pinnedListUuid"]:
                print(f"pin_home: {slug} already pinned")
            else:
                result = call("PATCH", f"/api/v1/dashboards/{dashboard['uuid']}/pinning")["results"]
                dashboard["pinnedListUuid"] = result.get("pinnedListUuid")
                print(f"pin_home: pinned {slug}")
        pinned_list = next((dashboards[s]["pinnedListUuid"] for s in slugs if s in dashboards and dashboards[s]["pinnedListUuid"]), None)
        if pinned_list:
            items = [{"type": "dashboard", "data": {"uuid": dashboards[s]["uuid"], "pinnedListOrder": i}}
                     for i, s in enumerate(slugs) if s in dashboards]
            call("PATCH", f"/api/v1/projects/{project}/pinned-lists/{pinned_list}/items/order", items)
            print(f"pin_home: order set ({', '.join(s for s in slugs if s in dashboards)})")
    except (urllib.error.URLError, KeyError, ValueError) as error:
        detail = error.read().decode()[:300] if isinstance(error, urllib.error.HTTPError) else ""
        print(f"pin_home: warning, {error} {detail}")


if __name__ == "__main__":
    main(sys.argv[1:])
