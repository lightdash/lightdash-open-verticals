"""Checks on the generated charts and dashboards in lightdash/."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent / "lightdash"
CHARTS = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((ROOT / "charts").glob("*.yml"))}
DASHBOARDS = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((ROOT / "dashboards").glob("*.yml"))}
SPACES = {yaml.safe_load(p.read_text())["slug"] for p in (ROOT / "spaces").glob("*.yml")}


def test_there_is_content():
    assert len(CHARTS) >= 12
    assert set(DASHBOARDS) == {"ai-hardware-coming-into-the-us", "the-ai-build-out", "ai-chips-and-data-centres", "who-earns-from-the-ai-build-out", "about-the-data"}
    assert SPACES == {"ai-hardware-imports", "ai-build-out"}


@pytest.mark.parametrize("slug", sorted(CHARTS))
def test_chart_reads_on_its_own(slug):
    chart = CHARTS[slug]
    assert len(chart["description"]) >= 80, "a chart's description must explain it without the dashboard around it"
    for text in (chart["name"], chart["description"]):
        assert "—" not in text and "–" not in text, "no em or en dashes"
    assert chart["name"][0].isupper()
    assert not re.search(r"(?:\b[A-Z][a-z]+ ){3}[A-Z][a-z]+\b", chart["name"]), "chart names are sentence case"


@pytest.mark.parametrize("slug", sorted(CHARTS))
def test_chart_points_at_real_places(slug):
    chart = CHARTS[slug]
    assert chart["spaceSlug"] in SPACES
    assert chart["dashboardSlug"] in DASHBOARDS
    explore = chart["tableName"]
    query = chart["metricQuery"]
    for field in query["dimensions"] + query["metrics"]:
        assert field.startswith(("fct_", "dim_", "data_sources_")), field
    calcs = {c["name"] for c in query["tableCalculations"]}
    mapping = chart["chartConfig"]["config"].get("fieldMapping", {})
    for field in mapping.values():
        assert field in calcs or field.startswith(("fct_", "dim_", "data_sources_")), field
    assert query["exploreName"] == explore


@pytest.mark.parametrize("slug", sorted(DASHBOARDS))
def test_dashboard_tiles_exist_and_every_chart_is_placed(slug):
    dashboard = DASHBOARDS[slug]
    placed = {t["properties"]["chartSlug"] for t in dashboard["tiles"] if t["type"] == "saved_chart"}
    assert placed <= set(CHARTS)
    assert {s for s, c in CHARTS.items() if c["dashboardSlug"] == slug} == placed
    for tile in dashboard["tiles"]:
        for text in (tile["properties"].get("title") or "", tile["properties"].get("content") or ""):
            assert "—" not in text
