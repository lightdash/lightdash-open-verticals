"""Checks on the generated charts and dashboards in lightdash/."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parent.parent / "lightdash"
CHARTS = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((ROOT / "charts").glob("*.yml"))}
DASHBOARDS = {p.stem: yaml.safe_load(p.read_text()) for p in sorted((ROOT / "dashboards").glob("*.yml"))}
SPACES = {yaml.safe_load(p.read_text())["slug"] for p in (ROOT / "spaces").glob("*.yml")}
GIFT_RETAILER_SPACE = "inside-a-gift-retailers-peak-season"


def test_there_is_content():
    assert len(CHARTS) >= 15
    assert set(DASHBOARDS) == {"how-britain-shops-at-christmas", "a-gift-retailers-peak-season", "about-the-data", "what-moves-christmas-shopping", "when-shops-go-bust", "britains-high-streets"}
    assert SPACES == {"how-britain-shops-at-christmas", GIFT_RETAILER_SPACE}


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
        assert field.startswith(("fct_", "dim_", "data_sources_", "card_all_", "card_shopping_", "retail_volume_", "card_online_", "uk_footfall_", "region_weather_")), field
    assert query["exploreName"] == explore


@pytest.mark.parametrize("slug", sorted(s for s, c in CHARTS.items() if c["spaceSlug"] == GIFT_RETAILER_SPACE))
def test_gift_retailer_chart_names_its_years(slug):
    assert re.search(r"2009|2010|2011", CHARTS[slug]["description"]), "say when the data is from so it never reads as current"


@pytest.mark.parametrize("slug", sorted(DASHBOARDS))
def test_dashboard_tiles_exist_and_every_chart_is_placed(slug):
    dashboard = DASHBOARDS[slug]
    placed = {t["properties"]["chartSlug"] for t in dashboard["tiles"] if t["type"] == "saved_chart"}
    assert placed <= set(CHARTS)
    assert {s for s, c in CHARTS.items() if c["dashboardSlug"] == slug} == placed
    for tile in dashboard["tiles"]:
        for text in (tile["properties"].get("title") or "", tile["properties"].get("content") or ""):
            assert "—" not in text


def test_every_data_app_is_on_a_dashboard():
    # CI uploads only the apps a dashboard tile points at, so an app with no tile would never reach Lightdash.
    apps = {p.name for p in (ROOT / "apps").iterdir() if (p / "lightdash-app.yml").exists()}
    placed = {t["properties"]["appSlug"] for d in DASHBOARDS.values() for t in d["tiles"] if t["type"] == "data_app"}
    assert apps and apps == placed
