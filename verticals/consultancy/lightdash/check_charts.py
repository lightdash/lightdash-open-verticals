"""Run every chart on every dashboard of the project, fresh, and fail if any errors or returns no rows.

Each tile is run with the cache cleared in both contexts (the chart on its own and the dashboard tile), so the
dashboards show the latest data after a rebuild. Needs LIGHTDASH_URL and LIGHTDASH_API_KEY.

Usage: python check_charts.py <project uuid>
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

NO_FILTERS = {"dimensions": [], "metrics": [], "tableCalculations": []}


def authorization(token: str) -> str:
    """Service account tokens (ldsvc_) are Bearer tokens; personal access tokens use ApiKey."""
    return f"Bearer {token}" if token.startswith("ldsvc_") else f"ApiKey {token}"


def call(path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        os.environ["LIGHTDASH_URL"] + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": authorization(os.environ["LIGHTDASH_API_KEY"]), "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def wait(project: str, query: str) -> dict:
    for _ in range(120):
        result = call(f"/api/v2/projects/{project}/query/{query}?page=1&pageSize=500")["results"]
        if result["status"] in ("ready", "error", "cancelled"):
            return result
        time.sleep(1)
    return {"status": "timeout"}


def main(project: str) -> int:
    failures = 0
    for dashboard in call(f"/api/v1/projects/{project}/dashboards")["results"]:
        for tile in call(f"/api/v1/dashboards/{dashboard['uuid']}")["results"]["tiles"]:
            if tile["type"] != "saved_chart":
                continue
            chart = tile["properties"]["savedChartUuid"]
            name = tile["properties"].get("chartSlug") or tile["properties"].get("chartName") or chart
            call(f"/api/v2/projects/{project}/query/chart", {"chartUuid": chart, "invalidateCache": True, "context": "chartView"})
            query = call(f"/api/v2/projects/{project}/query/dashboard-chart", {
                "tileUuid": tile["uuid"], "chartUuid": chart, "dashboardUuid": dashboard["uuid"],
                "dashboardFilters": NO_FILTERS, "dashboardSorts": [], "invalidateCache": True})["results"]["queryUuid"]
            result = wait(project, query)
            rows = len(result.get("rows") or [])
            ok = result["status"] == "ready" and rows > 0
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {rows:5} {dashboard['name']} / {name} {result.get('error') or ''}")
    print(f"{failures} failing")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
