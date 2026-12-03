import pytest

from loaders.sources import ons_consumer_prices as ons


def _payload(title: str, months: list[tuple[str, str, str]]) -> dict:
    return {"description": {"title": title}, "months": [{"year": y, "month": m, "value": v} for y, m, v in months]}


def test_parse_reads_months_from_1988():
    rows = ons.parse("D7DT", _payload("CPI INDEX 04.5.1 : ELECTRICITY 2015=100", [("1988", "January", "34.9"), ("1988", "February", "35")]))
    assert rows == [["D7DT", "Electricity", "1988-01-01", "34.9"], ["D7DT", "Electricity", "1988-02-01", "35"]]


def test_parse_refuses_the_wrong_series():
    with pytest.raises(ValueError, match="expected"):
        ons.parse("D7DU", _payload("CPI INDEX 04.5.1 : ELECTRICITY 2015=100", [("1988", "January", "1")]))


def test_parse_refuses_a_gap():
    with pytest.raises(ValueError, match="gap"):
        ons.parse("D7BT", _payload("CPI INDEX 00: ALL ITEMS 2015=100", [("1988", "January", "1"), ("1988", "March", "1")]))
