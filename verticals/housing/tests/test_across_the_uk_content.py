"""The Across the UK dashboard compares the four nations, so its charts must keep all four in view."""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1] / "lightdash"
DASHBOARD = yaml.safe_load((ROOT / "dashboards" / "across-the-uk.yml").read_text())
SLUGS = [t["properties"]["chartSlug"] for t in DASHBOARD["tiles"] if t["type"] == "saved_chart"]
CHARTS = {slug: yaml.safe_load((ROOT / "charts" / f"{slug}.yml").read_text()) for slug in SLUGS}
NATIONS = ["England", "Wales", "Scotland", "Northern"]


@pytest.mark.parametrize("slug", SLUGS)
def test_each_chart_belongs_to_the_dashboard(slug):
    assert CHARTS[slug]["dashboardSlug"] == "across-the-uk"


@pytest.mark.parametrize("slug", SLUGS)
def test_no_chart_filters_to_england_and_wales(slug):
    text = yaml.safe_dump(CHARTS[slug])
    assert "is_england_wales_local_authority" not in text
    assert "LIKE%20%27E%25%27" not in text, "the map's boundaries are cut to England and Wales"


@pytest.mark.parametrize("slug", [s for s in SLUGS if "splitBy" in yaml.safe_dump(CHARTS[s])])
def test_split_charts_colour_every_nation_the_same_way(slug):
    options = CHARTS[slug]["chartConfig"]["config"]["optionValues"]
    groups = options.get("splitColorGroups", "")
    for nation in NATIONS:
        assert f"={nation}=" in groups, f"{slug} has no colour for {nation}"


def test_the_map_draws_every_uk_council():
    (map_chart,) = [c for c in CHARTS.values() if c["chartConfig"]["type"] == "map"]
    assert "where=1%3D1" in map_chart["chartConfig"]["config"]["customGeoJsonUrl"]


@pytest.mark.parametrize("slug", SLUGS)
def test_each_chart_names_its_source(slug):
    description = CHARTS[slug]["description"]
    assert any(name in description for name in ("ONS", "HM Land Registry", "House Price Index", "Scottish Government"))
