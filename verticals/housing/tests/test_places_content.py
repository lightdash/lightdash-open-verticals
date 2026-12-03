"""Checks on the "What makes a place expensive" dashboard and its charts, read from the Lightdash YAML.

Each tile must read on its own in a sales demo, so the coverage rules live in the copy of every
tile that uses the figure: flood is England only and Wales has no comparable figure, crime is not
published for Greater Manchester and leaves out railway crime, the deprivation indices are one
nation per tile and never side by side, stops are placed by nearest postcode and are places not
services, inspection grades are the old framework's. The agent carries the same caveats.
"""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1] / "lightdash"
CHARTS = {p.stem: yaml.safe_load(p.read_text()) for p in (ROOT / "charts").glob("*.yml")}
DASHBOARDS = {p.stem: yaml.safe_load(p.read_text()) for p in (ROOT / "dashboards").glob("*.yml")}
AGENT = yaml.safe_load((ROOT / "ai-agents" / "housing-analyst.yml").read_text())
SLUG = "what-makes-a-place-expensive"
PLACES = DASHBOARDS.get(SLUG, {"tiles": [], "filters": {"dimensions": []}})
OTHERS = ["prices-and-sales", "market-health", "about-the-data"]
EM_DASH = "—"


def chart_tiles():
    return [t for t in PLACES["tiles"] if t["type"] == "saved_chart"]


def chart_of(tile):
    return CHARTS[tile["properties"]["chartSlug"]]


def query_fields(chart):
    """Every field id the chart's query touches: dimensions, metrics, filters, custom fields."""
    mq = chart["metricQuery"]
    found = set(mq.get("dimensions", [])) | set(mq.get("metrics", []))
    found |= set(re.findall(r"fieldId: (\S+)", yaml.safe_dump(mq.get("filters", {}))))
    for custom in mq.get("customDimensions", []) + mq.get("additionalMetrics", []):
        found |= {f"{t}_{c}" for t, c in re.findall(r"\$\{(\w+)\.(\w+)\}", custom.get("sql", ""))}
        if custom.get("dimensionId"):
            found.add(custom["dimensionId"])
    return found


def copy_of(tile):
    """What a viewer reads for a tile: its title, the chart's name and description, and the labels it draws."""
    chart = chart_of(tile)
    options = chart["chartConfig"].get("config", {}).get("optionValues", {}) or {}
    parts = [tile["properties"].get("title", ""), chart["name"], chart.get("description", "")]
    parts += [str(v) for v in options.values() if isinstance(v, str)]
    return re.sub(r"\s+", " ", " ".join(parts))


def tiles_using(word):
    return [t for t in chart_tiles() if any(word in f for f in query_fields(chart_of(t)))]


def markdown_text(dashboard):
    return " ".join(t["properties"].get("content", "") for t in dashboard["tiles"] if t["type"] == "markdown")


def test_dashboard_exists_in_home_truths():
    assert SLUG in DASHBOARDS, "the places dashboard is missing"
    assert PLACES["slug"] == SLUG and PLACES["spaceSlug"] == "home-truths"


def test_dashboard_links_to_the_other_three():
    text = markdown_text(PLACES)
    for slug in OTHERS:
        assert f"](../{slug}/view)" in text, f"no link to {slug}"


@pytest.mark.parametrize("slug", OTHERS)
def test_other_dashboards_link_here(slug):
    assert f"](../{SLUG}/view)" in markdown_text(DASHBOARDS[slug]), f"{slug} does not link to {SLUG}"


def test_opening_tile_says_what_is_england_only():
    first = min((t for t in PLACES["tiles"] if t["type"] == "markdown"), key=lambda t: t["y"])
    text = re.sub(r"\s+", " ", first["properties"]["content"])
    assert "real" in text and "public data" in text
    assert "England only" in text and "flood" in text.lower() and "school" in text.lower()


def test_deprivation_tiles_are_one_nation_each():
    english = welsh = 0
    for tile in chart_tiles():
        fields = query_fields(chart_of(tile))
        has_english = any("english_" in f and "deprivation" in f for f in fields)
        has_welsh = any("welsh_" in f and "deprivation" in f for f in fields)
        assert not (has_english and has_welsh), f"{tile['tileSlug']} puts both deprivation indices in one chart"
        english += has_english
        welsh += has_welsh
        if has_english or has_welsh:
            nation = "England" if has_english else "Wales"
            assert f"{nation} only" in copy_of(tile), f"{tile['tileSlug']} must say {nation} only"
    assert english >= 1 and welsh >= 1, "price against deprivation needs a tile for each nation"


def test_flood_tiles_say_england_only_and_name_wales():
    tiles = tiles_using("flood")
    assert tiles, "no flood tile"
    for tile in tiles:
        assert "England only: no comparable figure is published for Wales" in copy_of(tile), tile["tileSlug"]
        assert "100%" in copy_of(tile) and "caravan" in copy_of(tile), f"{tile['tileSlug']}: say why a share can pass 100%"


def test_crime_tiles_say_not_published():
    tiles = tiles_using("crime")
    assert tiles, "no crime tile"
    for tile in tiles:
        text = copy_of(tile)
        assert "Greater Manchester" in text and "not published" in text, tile["tileSlug"]
        # The 12-month figures add every force's rows, so railway crimes are absent only because British Transport
        # Police stopped publishing; the copy says why rather than claiming they are left out.
        assert BTP_NONE in text, f"{tile['tileSlug']}: say why railway crime is not in the figures"
        assert "are not included" not in text, tile["tileSlug"]


BTP_NONE = "British Transport Police has published none since February 2025, so railway crimes are not in these figures"


def test_opening_tile_and_rollup_say_why_railway_crime_is_missing():
    first = min((t for t in PLACES["tiles"] if t["type"] == "markdown"), key=lambda t: t["y"])
    assert "British Transport Police has published none since February 2025" in re.sub(
        r"\s+", " ", first["properties"]["content"]
    )
    places = yaml.safe_load((ROOT.parent / "dbt/models/marts/_places.yml").read_text())
    rollup = next(m for m in places["models"] if m["name"] == "agg_neighbourhood")
    column = next(c for c in rollup["columns"] if c["name"] == "crimes_last_12_months")
    texts = [column["description"]] + [m["description"] for m in column["config"]["meta"]["metrics"].values()]
    assert all(BTP_NONE in t for t in texts), [t for t in texts if BTP_NONE not in t]


def test_stop_tiles_say_nearest_postcode_and_one_bus_a_week():
    tiles = tiles_using("stops") + tiles_using("rail_stations")
    assert tiles, "no stops tile"
    for tile in tiles:
        text = copy_of(tile)
        assert "placed by nearest postcode" in text, tile["tileSlug"]
        assert "one bus a week counts the same as a busy one" in text, tile["tileSlug"]


def test_inspection_tiles_say_england_only_and_old_framework():
    tiles = tiles_using("schools")
    assert tiles, "no inspection tile"
    for tile in tiles:
        text = copy_of(tile)
        assert "England only" in text and "old framework" in text, tile["tileSlug"]


def test_census_tiles_say_march_2021():
    census = ("households_", "workers_", "residents_aged")
    tiles = [t for t in chart_tiles() if any(c in f for f in query_fields(chart_of(t)) for c in census)]
    assert tiles, "no census tile"
    for tile in tiles:
        assert "March 2021" in copy_of(tile), tile["tileSlug"]


def test_energy_tiles_say_the_year_is_not_a_calendar_year():
    tiles = tiles_using("electricity") + tiles_using("gas_")
    assert tiles, "no energy tile"
    for tile in tiles:
        assert "not calendar years" in copy_of(tile), tile["tileSlug"]


def test_every_chart_tile_states_its_period():
    period = re.compile(r"\b(19|20)\d\d\b|\bmonths\b|\bsnapshot\b|\{agg_neighbourhood_\w+_label\}")
    for tile in chart_tiles():
        assert period.search(copy_of(tile)), f"{tile['tileSlug']}: no period in its title or description"


def test_every_chart_tile_states_its_nations():
    for tile in chart_tiles():
        text = copy_of(tile)
        assert "England and Wales" in text or "England only" in text or "Wales only" in text, tile["tileSlug"]


def test_leading_tiles_use_custom_chart_types():
    tiles = chart_tiles()
    assert tiles
    first_row = min(t["y"] for t in tiles)
    leading = [t for t in tiles if t["y"] == first_row]
    for tile in leading:
        assert chart_of(tile)["chartConfig"]["type"] == "data_app_viz", f"{tile['tileSlug']} leads but is not a custom chart type"


def test_custom_chart_types_are_installed():
    installed = {p.name for p in (ROOT / "chart-types").iterdir() if (p / "lightdash-app.yml").exists()}
    for tile in chart_tiles():
        config = chart_of(tile)["chartConfig"]
        if config["type"] == "data_app_viz":
            assert config["config"]["dataAppVizSlug"] in installed, tile["tileSlug"]


def test_there_is_a_map():
    maps = [t for t in chart_tiles() if chart_of(t)["chartConfig"]["type"] == "map"]
    area = [t for t in maps if chart_of(t)["chartConfig"]["config"].get("locationType") == "area"]
    points = [t for t in maps if chart_of(t)["chartConfig"]["config"].get("locationType") == "scatter"]
    assert area, "no map by local authority"
    assert points, "no map of neighbourhood centre points"
    boundary = CHARTS["median-price-by-local-authority-map"]["chartConfig"]["config"]["customGeoJsonUrl"]
    for tile in area:
        config = chart_of(tile)["chartConfig"]["config"]
        assert config["customGeoJsonUrl"] == boundary, "use the ONS boundary already in use"
        assert config.get("noDataColor"), "areas with no figure need the no-data colour"


def test_neighbourhood_tiles_default_to_one_local_authority():
    for tile in chart_tiles():
        chart = chart_of(tile)
        if "dim_neighbourhood_lsoa_name" in chart["metricQuery"]["dimensions"] and chart["chartConfig"]["type"] in ("map", "table"):
            filters = yaml.safe_dump(chart["metricQuery"]["filters"])
            assert "dim_neighbourhood_local_authority_name" in filters, f"{tile['tileSlug']} must pick one local authority"


def test_dashboard_filter_targets_every_chart_tile():
    local_authority = next(f for f in PLACES["filters"]["dimensions"] if f["label"] == "Local authority")
    assert local_authority["target"]["fieldId"] == "dim_neighbourhood_local_authority_name"
    # The national decile summaries have no local authority; the filter is switched off for them (and they say so).
    explores = {chart_of(t)["metricQuery"]["exploreName"] for t in chart_tiles() if t["tileSlug"] not in DECILE_SUMMARIES}
    assert explores == {"dim_neighbourhood"}, explores
    assert all(local_authority["tileTargets"].get(slug) is False for slug in DECILE_SUMMARIES)


def raw_files():
    """The dashboard and its chart files as written on disk (a YAML dump would escape the characters)."""
    files = [ROOT / "dashboards" / f"{SLUG}.yml"]
    files += [ROOT / "charts" / f"{t['properties']['chartSlug']}.yml" for t in chart_tiles()]
    return {p.name: p.read_text(encoding="utf-8") for p in files}


def test_no_em_dashes_in_dashboard_copy():
    found = [name for name, text in raw_files().items() if EM_DASH in text]
    assert not found, f"em dash in: {found}"


# Edition-specific wording the next weekly refresh would make wrong.
STALE_PHRASES = ["January 2026", "(2024)", "2024)", "Gloucestershire", "Cumbria", "about 120", "Spring 2026"]


def test_no_copy_that_the_next_refresh_makes_wrong():
    found = [(name, phrase) for name, text in raw_files().items() for phrase in STALE_PHRASES if phrase in text]
    assert not found, found


def test_agent_knows_the_places_explores_and_caveats():
    text = re.sub(r"\s+", " ", AGENT["instruction"])
    for phrase in [
        "Neighbourhoods", "Street crime", "Energy use", "Population", "Schools",
        "Greater Manchester", "British Transport Police",
        "England only: no comparable figure is published for Wales",
        "never compare", "March 2021", "not services", "nearest 100", "not calendar years",
        "What makes a place expensive",
    ]:
        assert phrase in text, f"agent instruction is missing: {phrase}"


DECILE_SUMMARIES = {
    "price-by-english-deprivation-decile": ("agg_english_deprivation_decile_prices", "England only"),
    "price-by-welsh-deprivation-decile": ("agg_welsh_deprivation_decile_prices", "Wales only"),
}


@pytest.mark.parametrize("slug", DECILE_SUMMARIES)
def test_deprivation_tiles_draw_from_the_decile_summaries(slug):
    """One row per decile with the exact quartiles worked out in dbt, so the tile draws in seconds (the English tile
    drew 33,299 neighbourhood rows and took 25 to 48 s)."""
    explore, nation = DECILE_SUMMARIES[slug]
    chart = CHARTS[slug]
    assert chart["metricQuery"]["exploreName"] == explore
    assert not [d for d in chart["metricQuery"]["dimensions"] if "lsoa" in d], "one row per decile, not per neighbourhood"
    tile = next(t for t in chart_tiles() if t["properties"]["chartSlug"] == slug)
    text = copy_of(tile)
    for phrase in [nation, "never compared", "36 months", "fewer than 10", "have no price", "lower quartile", "median"]:
        assert phrase in text, f"{slug}: missing {phrase!r}"
    for phrase in ["£1.5", "1.5 million", "little while"]:
        assert phrase not in text, f"{slug}: stale {phrase!r}"
    assert PLACES["filters"]["dimensions"][0]["tileTargets"].get(slug) is False, "the decile summaries are national"
    assert "local authority filter does not apply" in text


def test_a_check_fails_the_weekly_run_if_transport_police_publish_again():
    # The crime copy says British Transport Police has published none since February 2025. If it resumes,
    # that copy is wrong, and this dbt check (run after the deploy, with the freshness checks) says so.
    check = ROOT.parent / "dbt/tests/freshness/transport_police_still_publish_nothing.sql"
    sql = check.read_text()
    assert "tags=['freshness']" in sql
    assert "is_transport_police_published" in sql and "date '2025-02-01'" in sql


def test_decile_price_metrics_describe_their_fallback():
    places = (ROOT.parent / "dbt/models/marts/_places.yml").read_text()
    assert "it shows the highest decile's figure" not in places.replace("''", "'")
    assert places.count("otherwise it shows the largest figure among the deciles in view") == 10


def test_opening_tile_says_which_tiles_ignore_the_filter():
    first = min((t for t in PLACES["tiles"] if t["type"] == "markdown"), key=lambda t: t["y"])
    text = re.sub(r"\s+", " ", first["properties"]["content"])
    assert "to see its own figures;" not in text
    assert "The two deprivation tiles and the two tiles that compare every council always show all areas" in text


def test_no_unused_custom_chart_type_is_vendored():
    installed = {p.name for p in (ROOT / "chart-types").iterdir() if (p / "lightdash-app.yml").exists()}
    used = {
        chart_of(t)["chartConfig"]["config"]["dataAppVizSlug"]
        for dashboard in ROOT.glob("dashboards/*.yml")
        for t in yaml.safe_load(dashboard.read_text())["tiles"]
        if t["type"] == "saved_chart" and chart_of(t)["chartConfig"]["type"] == "data_app_viz"
    }
    assert installed == used, installed ^ used


CERTIFICATE_FIELDS = ("energy_certificates", "energy_rating", "property_age", "floor_area")
SNAPSHOT_LABELS = {"dim_neighbourhood_energy_certificates_snapshot_label"}
SNAPSHOT_LABEL = "dim_neighbourhood_energy_certificates_snapshot_label"
UNTIL_CHOSEN = "England and Wales until a local authority is chosen"


def certificate_tiles():
    return [t for t in chart_tiles() if any(c in f for f in query_fields(chart_of(t)) for c in CERTIFICATE_FIELDS)]


def test_there_are_floor_area_rating_and_age_tiles():
    fields = {f for t in certificate_tiles() for f in query_fields(chart_of(t))}
    assert "dim_neighbourhood_median_of_neighbourhood_median_floor_areas" in fields, "no floor area tile"
    assert {f"dim_neighbourhood_share_energy_rating_{r}" for r in "abcdefg"} <= fields, "no rating mix tile"
    assert any("share_property_age_" in f for f in fields), "no property age tile"


def test_certificate_tiles_take_the_snapshot_date_from_the_data():
    tiles = certificate_tiles()
    assert len(tiles) == 3, [t["tileSlug"] for t in tiles]
    for tile in tiles:
        chart = chart_of(tile)
        dimensions = set(chart["metricQuery"]["dimensions"])
        assert dimensions & SNAPSHOT_LABELS, f"{tile['tileSlug']}: the snapshot date must come from the data"
        text = copy_of(tile)
        assert "snapshot" in text and UNTIL_CHOSEN in text, tile["tileSlug"]
        assert "newest certificate" in text and "fewer than 10" in text, tile["tileSlug"]
        assert not re.search(r"\b\d{1,2} (January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d\b", text), tile["tileSlug"]


def test_certificate_tiles_follow_the_local_authority_filter_and_the_opening_tile_says_so():
    targets = PLACES["filters"]["dimensions"][0]["tileTargets"]
    for tile in certificate_tiles():
        assert targets.get(tile["tileSlug"], True) is not False, tile["tileSlug"]
    first = min((t for t in PLACES["tiles"] if t["type"] == "markdown"), key=lambda t: t["y"])
    text = re.sub(r"\s+", " ", first["properties"]["content"])
    assert "energy certificates" in text
    assert "the energy certificate tiles" in text.split("Choose a local authority at the top", 1)[1].split(".", 1)[0]


def test_certificate_tile_titles_name_no_place():
    # The tiles follow the local authority filter, so a title naming England and Wales would be untrue once one is
    # chosen; the description says what the tile shows until then.
    for tile in certificate_tiles():
        for title in (tile["properties"]["title"], chart_of(tile)["name"]):
            assert "England" not in title and "Wales" not in title, title


def test_floor_area_tile_title_fits_and_says_median():
    tile = next(t for t in certificate_tiles() if t["tileSlug"] == "places-floor-area-headline")
    title = tile["properties"]["title"]
    assert "median" in title.lower() and len(title) <= 28 and tile["w"] == 8, title
    label = chart_of(tile)["chartConfig"]["config"]["optionValues"]["label"]
    assert "m²" in label or "square metres" in label, label
    assert "middle of the neighbourhoods" in label and "{dim_neighbourhood_energy_certificates_" in label, label


@pytest.mark.parametrize("slug", ["energy-rating-mix", "property-age-mix"])
def test_mix_tiles_read_the_axis_title_and_the_date_as_one_phrase(slug):
    # An empty axis title falls back to the field label, drawn sideways and clipped, and a long category squeezes
    # the plot; so the category is the short date from the data and the axis title says what the date is.
    config = CHARTS[slug]["chartConfig"]["config"]
    assert config["layout"]["xField"] == SNAPSHOT_LABEL
    assert CHARTS[slug]["metricQuery"]["dimensions"] == [SNAPSHOT_LABEL]
    assert config["eChartsConfig"]["xAxis"][0].get("name") == "Certificates lodged up to"


def test_agent_knows_the_energy_certificate_fields():
    text = re.sub(r"\s+", " ", AGENT["instruction"])
    for phrase in [
        "energy performance certificates", "snapshot", "once per home", "newest certificate",
        "about three quarters of homes", "fewer than 10", "no address", "Energy certificate snapshot",
    ]:
        assert phrase in text, f"agent instruction is missing: {phrase}"


def test_no_unused_certificate_label_field():
    places = (ROOT.parent / "dbt/models/marts/_places.yml").read_text()
    assert "energy_certificates_lodged_label" not in places
