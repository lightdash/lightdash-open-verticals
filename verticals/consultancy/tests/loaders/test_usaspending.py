import datetime as dt

from loaders.sources import usaspending as u


def test_fiscal_months_map_to_calendar_months():
    assert u.fiscal_month_to_date(2008, 1) == "2007-10-01"
    assert u.fiscal_month_to_date(2008, 3) == "2007-12-01"
    assert u.fiscal_month_to_date(2008, 4) == "2008-01-01"
    assert u.fiscal_month_to_date(2026, 12) == "2026-09-01"


def test_current_fiscal_year_turns_in_october():
    assert u.current_fiscal_year(dt.date(2026, 9, 30)) == 2026
    assert u.current_fiscal_year(dt.date(2026, 10, 1)) == 2027


def test_future_months_are_dropped():
    payload = {"results": [
        {"aggregated_amount": 10.0, "time_period": {"fiscal_year": "2027", "month": "2"}},
        {"aggregated_amount": 0, "time_period": {"fiscal_year": "2027", "month": "3"}},
    ]}
    assert u.parse_months("5416", payload, dt.date(2026, 11, 15)) == [["5416", "2026-11-01", 2027, 10.0]]
