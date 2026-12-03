import pytest

from loaders.sources import fed_twd_rate
from loaders.sources.fed_twd_rate import check_rows, parse

PAGE = ('<tr><th id="r1" headers="a1"> 3-JAN-00 </th><td headers="a2 r1">31.3800</td></tr>'
        '<tr><th id="r1" headers="a1"> 26-NOV-26 </th><td headers="a2 r1">ND</td></tr>')


def test_rates_and_holidays():
    assert parse(PAGE) == [["2000-01-03", 31.38], ["2026-11-26", ""]]


def test_a_bad_rate_stops_the_load():
    with pytest.raises(ValueError, match="not a rate"):
        parse(PAGE.replace("31.3800", "abc"))


def test_a_short_page_stops_the_load(monkeypatch):
    monkeypatch.setattr(fed_twd_rate, "MINIMUM_ROWS", 3)
    with pytest.raises(ValueError, match="truncated"):
        check_rows(parse(PAGE))
