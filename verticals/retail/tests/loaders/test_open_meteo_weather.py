import pytest

from loaders.sources.open_meteo_weather import PLACES, check_coverage, parse_places


def place_body(times, temps, rain, snow):
    return {"daily": {"time": times, "temperature_2m_mean": temps, "temperature_2m_min": temps, "temperature_2m_max": temps,
                      "precipitation_sum": rain, "snowfall_sum": snow, "sunshine_duration": [3600.0] * len(times)}}


def test_each_place_and_day_becomes_a_row():
    places = PLACES[:2]
    rows = parse_places(places, [place_body(["2025-12-01"], [4.5], [1.2], [0.0]), place_body(["2025-12-01"], [2.0], [0.0], [0.7])])
    assert rows[0] == [places[0][0], places[0][1], "2025-12-01", "4.5", "4.5", "4.5", "1.2", "0", "1"]
    assert rows[1][1] == places[1][1]


def test_days_without_a_temperature_are_left_out():
    rows = parse_places(PLACES[:1], [place_body(["2025-12-01", "2025-12-02"], [4.5, None], [0.0, None], [0.0, None])])
    assert [r[2] for r in rows] == ["2025-12-01"]


def test_a_response_per_place_is_required():
    with pytest.raises(ValueError, match="places"):
        parse_places(PLACES[:2], [place_body(["2025-12-01"], [1.0], [0.0], [0.0])])


def test_every_footfall_region_has_one_place():
    regions = [region for _, region, _, _ in PLACES]
    assert len(regions) == len(set(regions)) == 12
    assert "London" in regions and "Northern Ireland" in regions


def test_a_place_with_too_few_days_fails():
    with pytest.raises(ValueError, match="only 1 days"):
        check_coverage([["London", "London", "2025-12-01", "1", "1", "1", "0", "0", "1"]], newest_expected="2025-12-01")


def test_newest_day_too_old_fails():
    rows = [["London", "London", f"2026-10-0{i + 1}", "1", "1", "1", "0", "0", "1"] for i in range(3)]
    with pytest.raises(ValueError, match="newest day 2026-10-03"):
        check_coverage(rows, newest_expected="2026-12-01", minimum_days=1)
