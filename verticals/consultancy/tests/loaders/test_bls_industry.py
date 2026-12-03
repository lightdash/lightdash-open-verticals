import pytest

from loaders.sources import bls_industry as b


def payload(series_id, points):
    return {"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"seriesID": series_id, "data": points}]}}


def point(year, period, value, prelim=False):
    return {"year": str(year), "period": period, "value": value,
            "footnotes": [{"code": "P", "text": "preliminary"}] if prelim else [{}]}


def test_series_ids_are_built_from_naics():
    assert "CEU6054160001" in b.SERIES and "CEU6054000003" in b.SERIES
    assert b.SERIES["CEU6054160001"] == ("5416", "employees_thousands")


def test_parse_keeps_months_and_flags_preliminary():
    rows = b.parse(payload("CEU6054160001", [point(2026, "M10", "1924.1", True), point(2026, "M13", "1900"),
                                             point(2026, "M09", "-")]))
    assert rows == [["CEU6054160001", "5416", "employees_thousands", "2026-10-01", 1924.1, True]]


def test_a_missing_series_stops_the_load():
    rows = b.parse(payload("CEU6054160001", [point(2026, "M10", "1")]))
    with pytest.raises(ValueError, match="no data for"):
        b.check_series(rows)
