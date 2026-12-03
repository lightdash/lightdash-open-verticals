"""Checks on the Market health dashboard and its charts, read from the Lightdash YAML.

The England-only headlines must read as intentionally empty for a Welsh council: the custom big
number draws an en dash when there is no figure, so its default value colour is a pale grey and a
rule that every number meets turns real figures back to ink. Their labels carry no `{field}`
template (a template prints raw when there are no rows) and say plainly there is no figure for
Wales, and the figure is named in a line that only appears with data.
"""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1] / "lightdash"
CHARTS = {p.stem: yaml.safe_load(p.read_text()) for p in (ROOT / "charts").glob("*.yml")}
DASHBOARDS = {p.stem: yaml.safe_load(p.read_text()) for p in (ROOT / "dashboards").glob("*.yml")}
MARKET_HEALTH = DASHBOARDS["market-health"]

ENGLAND_ONLY_HEADLINES = ["band-d-council-tax-headline-year", "net-additional-homes-headline-year"]
ENGLAND_ONLY_TILES = ENGLAND_ONLY_HEADLINES + ["homes-added-by-financial-year", "major-housing-applications-by-year"]
# The colours the dashboard's own tiles use.
PALETTE = {"#2e7d5b", "#1f6f8b", "#c8553d", "#9cc5d4"}


def options(slug):
    return CHARTS[slug]["chartConfig"]["config"]["optionValues"]


def tile(slug):
    return next(t for t in MARKET_HEALTH["tiles"] if t.get("tileSlug") == slug)


@pytest.mark.parametrize("slug", ENGLAND_ONLY_HEADLINES)
def test_england_only_headline_has_no_template_in_its_label(slug):
    label = options(slug)["label"]
    assert "{" not in label, f"{slug}: a template prints raw for a Welsh council: {label}"
    assert "Wales" in label or "Welsh" in label, f"{slug}: the label must say there is no figure for Wales"


@pytest.mark.parametrize("slug", ENGLAND_ONLY_HEADLINES)
def test_england_only_headline_draws_no_black_bar_when_empty(slug):
    opts = options(slug)
    assert opts.get("valueColor", "").startswith("var(--ld-gray"), f"{slug}: the empty dash must be pale"
    assert opts.get("rule1Operator") == "gte" and float(opts["rule1Threshold"]) <= -1e9, (
        f"{slug}: every real figure must meet rule 1"
    )
    assert opts.get("rule1Apply", "text") == "text" and "--ld-ink" in opts.get("rule1Color", "")


@pytest.mark.parametrize("slug", ENGLAND_ONLY_HEADLINES)
def test_england_only_headline_names_the_figure_when_there_is_one(slug):
    # The comparison line only appears with a figure, so a template there never prints raw.
    label = options(slug)["comparisonLabel"]
    fields = re.findall(r"\{([a-z0-9_]+)\}", label)
    assert fields, f"{slug}: the comparison line must name the year shown"
    assert set(fields) <= set(CHARTS[slug]["metricQuery"]["dimensions"]), f"{slug}: {fields} not in the query"


def test_england_only_section_says_so_in_plain_words():
    heading = next(t for t in MARKET_HEALTH["tiles"] if t["type"] == "heading" and "supply" in t["properties"]["text"])
    text = heading["properties"]["text"]
    assert "England only" in text and "Welsh" in text, text


def test_band_d_names_the_area_and_year_shown():
    label = options("band-d-council-tax-headline-year")["comparisonLabel"]
    assert "{fct_council_tax_levels_area_name_current}" in label


@pytest.mark.parametrize("slug", ["affordability-ratio-by-year", "average-rent-by-month"])
def test_afford_trends_use_the_dashboard_palette(slug):
    groups = options(slug).get("splitColorGroups", "")
    colours = set(re.findall(r"#[0-9a-fA-F]{6}", groups))
    assert colours and colours <= PALETTE, f"{slug}: series colour must come from the dashboard palette"
    assert options(slug).get("layout", "combined") == "combined", f"{slug}: panels ignore colour groups"


@pytest.mark.parametrize("name", sorted(DASHBOARDS))
def test_tile_chart_names_match_the_charts(name):
    for t in DASHBOARDS[name]["tiles"]:
        if t["type"] != "saved_chart":
            continue
        slug = t["properties"]["chartSlug"]
        assert t["properties"]["chartName"] == CHARTS[slug]["name"], f"{name}: tile {slug} has a stale chartName"


@pytest.mark.parametrize("slug", ["possession-claims-rate-headline-year", "repossessions-rate-headline-year"])
def test_possession_headline_titles_give_the_nations(slug):
    assert "England and Wales" in tile(slug)["properties"]["title"]


def test_about_the_data_shows_every_attribution_line():
    """Each publisher's statement must be visible on the About page, not only in the registry."""
    import re
    from pathlib import Path

    import yaml

    root = Path(__file__).resolve().parents[1]
    sources = yaml.safe_load((root / "sources.yml").read_text())["sources"]
    dashboard = yaml.safe_load((root / "lightdash/dashboards/about-the-data.yml").read_text())
    text = " ".join(
        re.sub(r"\s+", " ", tile["properties"].get("content", ""))
        for tile in dashboard["tiles"] if tile["type"] == "markdown"
    )
    missing = [
        (source["id"], line)
        for source in sources for line in source["attribution"]
        if re.sub(r"\s+", " ", line) not in text
    ]
    assert not missing, missing


def test_about_the_data_names_sources_watched_by_hand():
    about = DASHBOARDS["about-the-data"]
    text = " ".join(t["properties"].get("content", "") for t in about["tiles"] if t["type"] == "markdown")
    assert "Watched by hand" in text and "Welsh Index of Multiple Deprivation" in text
    table = CHARTS["data-sources-and-loads"]
    assert "data_sources_manual" in table["metricQuery"]["dimensions"], "the sources table must show which are loaded by hand"


# A named Ofcom release, season or snapshot month goes stale at the next twice-yearly update; the sources table on
# the same page shows the edition actually loaded.
OFCOM_EDITION = re.compile(
    r"Connected Nations update|(Spring|Summer|Autumn|Winter) 20\d\d|"
    r"(January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d"
)


def about_lines():
    about = DASHBOARDS["about-the-data"]
    text = "\n".join(t["properties"].get("content", "") for t in about["tiles"] if t["type"] == "markdown")
    return [line for line in text.splitlines() if line.strip()]


def test_about_the_data_names_no_ofcom_edition():
    ofcom = [line for line in about_lines() if "Ofcom" in line]
    assert ofcom, "the Ofcom attribution must be on the page"
    stale = [line for line in ofcom if OFCOM_EDITION.search(line)]
    assert not stale, stale
    assert any("Source: Ofcom, Connected Nations" in line and "sources table" in line for line in ofcom)
    sources = yaml.safe_load((ROOT.parent / "sources.yml").read_text())["sources"]
    ofcom_source = next(s for s in sources if s["id"] == "ofcom_broadband")
    assert not [line for line in ofcom_source["attribution"] if OFCOM_EDITION.search(line)]


def test_connectivity_licence_quotes_the_file():
    """The connectivity file's metadata says "license: TBA"; it does not state none."""
    sources = yaml.safe_load((ROOT.parent / "sources.yml").read_text())["sources"]
    connectivity = next(s for s in sources if s["id"] == "dft_connectivity")
    texts = {
        "sources.yml": " ".join([connectivity["licence"], *connectivity["attribution"]]),
        "about-the-data": " ".join(about_lines()),
        "README.md": (ROOT.parent / "README.md").read_text(),
        "how-it-works.md": (ROOT.parent / "docs/how-it-works.md").read_text(),
        "_places.yml": (ROOT.parent / "dbt/models/marts/_places.yml").read_text(),
    }
    assert not [name for name, text in texts.items() if "file itself states none" in text]
    assert "license: TBA" in texts["sources.yml"] and "license: TBA" in texts["about-the-data"]
