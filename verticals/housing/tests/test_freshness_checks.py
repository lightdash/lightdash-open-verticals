"""Every stage 2, 3 and 4 raw table with a publishing calendar has a freshness check, so a publisher
that stops publishing fails the weekly run instead of being skipped quietly (the loaders' own calendar
guards never run when the edition has not changed: see loaders/run.py). Tables with no calendar are
listed in NO_CALENDAR with the reason, and named in docs/how-it-works.md."""
import re
from pathlib import Path

import pytest

from loaders.registry import load_sources

ROOT = Path(__file__).resolve().parents[1]
FRESHNESS = ROOT / "dbt" / "tests" / "freshness"
README = ROOT / "docs" / "how-it-works.md"
SOURCES = load_sources(ROOT / "sources.yml")


def _tables(stage):
    return sorted(table for source in SOURCES if source.stage == stage for table in source.tables)


STAGE_2_TABLES = _tables(2)
STAGE_3_TABLES = _tables(3)
STAGE_4_TABLES = _tables(4)

# Tables that cannot go stale on a calendar, with the reason.
NO_CALENDAR = {
    "census_2021": "a one-off snapshot of 21 March 2021",
    "english_deprivation": "editions years apart with no fixed date (2010, 2015, 2019, 2025)",
    "welsh_deprivation": "editions years apart with no fixed date, each on a new page a person points the loader at",
    "flood_risk_properties": "updated by the Environment Agency as needed, with no calendar",
    "energy_certificates": "a register that grows every day, so an old newest row would mean a broken load, not a late publisher; it is loaded by hand, so its snapshot date is on the dashboard instead",
    "transport_connectivity": "one edition so far, and the next update is 'TBD'",
}

CHECKED_TABLES = sorted(table for table in STAGE_2_TABLES + STAGE_3_TABLES + STAGE_4_TABLES if table not in NO_CALENDAR)


def test_table_counts():
    assert len(STAGE_2_TABLES) == 18
    assert len(STAGE_3_TABLES) == 16
    assert len(STAGE_4_TABLES) == 6
    assert len(CHECKED_TABLES) == 34


@pytest.mark.parametrize("table", CHECKED_TABLES)
def test_each_checked_table_has_a_freshness_check(table):
    check = FRESHNESS / f"{table}_is_fresh.sql"
    assert check.exists(), f"no freshness check for {table}: add {check.relative_to(ROOT)}"
    sql = check.read_text()
    assert "tags=['freshness']" in sql, f"{check.name} is not tagged freshness, so make freshness skips it"
    assert re.search(r"date_diff\(current_date\(\), .+, day\)\s*> (\d+|if\()", sql), f"{check.name} has no day threshold"
    # A date that cannot be read must fail the check, not pass it as a null.
    assert "is null" in sql, f"{check.name} passes when the newest date is null"
    assert sql.lstrip().startswith("{{ config"), f"{check.name} must start with its config"
    assert re.search(r"^-- .*(publish|release)", sql, re.M | re.I), f"{check.name} must say the publisher's cadence"


def _readme_section(heading):
    text = README.read_text()
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1) if match else None


@pytest.mark.parametrize("table", sorted(NO_CALENDAR))
def test_every_exemption_has_a_reason_and_is_in_the_readme(table):
    assert NO_CALENDAR[table].strip(), f"{table} is exempt with no reason"
    assert not (FRESHNESS / f"{table}_is_fresh.sql").exists(), f"{table} is exempt but has a freshness check"
    section = _readme_section("Sources with no freshness check")
    assert section is not None, "README has no heading 'Sources with no freshness check'"
    assert f"`{table}`" in section, f"{table} is not named under 'Sources with no freshness check' in the README"
