import pytest

from loaders.sources.ons_consumer_prices import SERIES, parse_series


def body(*months, title="CPI INDEX 00: ALL ITEMS 2015=100"):
    return {"description": {"title": title, "releaseDate": "2026-11-18T00:00:00.000Z"},
            "months": [{"date": d, "value": v} for d, v in months]}


def test_months_become_rows_with_a_first_day():
    rows = parse_series("D7BT", body(("2026 SEP", "144.1"), ("2026 OCT", "144.9")))
    assert rows == [["D7BT", "All items", "2026-09-01", "144.1"], ["D7BT", "All items", "2026-10-01", "144.9"]]


def test_blank_values_are_left_out():
    assert parse_series("D7BT", body(("2026 OCT", ""))) == []


def test_text_in_a_value_fails():
    with pytest.raises(ValueError, match="not a plain number"):
        parse_series("D7BT", body(("2026 OCT", "n/a")))


def test_a_series_whose_title_has_changed_meaning_fails():
    with pytest.raises(ValueError, match="title"):
        parse_series("D7BT", body(("2026 OCT", "1"), title="CPIH INDEX 00: ALL ITEMS 2015=100"))


def test_the_four_series_are_all_items_food_clothing_and_household_goods():
    assert set(SERIES) == {"D7BT", "D7BU", "D7BW", "D7BY"}
