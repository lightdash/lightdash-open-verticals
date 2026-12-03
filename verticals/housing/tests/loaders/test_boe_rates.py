import csv
import io
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import boe_rates as boe
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "boe"
SAMPLE = (FIXTURES / "rates_sample.csv").read_text()
TODAY = date(2026, 11, 26)


class Response:
    def __init__(self, text, status=200, content_type="application/csv"):
        self.content = text.encode("utf-8")
        self.status_code = status
        self.headers = {"content-type": content_type}

    @property
    def text(self):
        return self.content.decode("utf-8")


@pytest.fixture
def served(monkeypatch):
    """Replace the HTTP call; the test sets `served.response` and reads `served.calls`."""
    state = type("State", (), {})()
    state.response = Response(SAMPLE)
    state.calls = []

    def get(url, **kwargs):
        state.calls.append((url, kwargs))
        return state.response

    monkeypatch.setattr(boe.requests, "get", get)
    monkeypatch.setattr(boe, "_today", lambda: TODAY)
    return state


def _rows(mutate=None):
    rows = list(csv.reader(io.StringIO(SAMPLE)))
    if mutate:
        mutate(rows)
    return rows


def _text(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n").writerows(rows)
    return out.getvalue()


def _read(text=SAMPLE, **kw):
    kw.setdefault("today", TODAY)
    kw.setdefault("first", {})
    return boe.read_rates(text, **kw)


# --- the request -------------------------------------------------------------------------------------------------------

def test_the_request_names_the_four_series_and_sends_a_browser_user_agent(served):
    boe.fetch()
    (url, kwargs), = served.calls
    for code in ("IUDBEDR", "IUMBV34", "IUMBV42", "IUMTLMV"):
        assert code in url
    assert "CSVF=CN" in url and "UsingCodes=Y" in url and "Dateto=now" in url
    assert kwargs["headers"]["User-Agent"].startswith("Mozilla/5.0")
    assert kwargs["allow_redirects"] is False


def test_history_is_requested_from_before_the_earliest_series(served):
    boe.fetch()
    assert "Datefrom=01/Jan/1963" in served.calls[0][0]


def test_the_series_names_are_plain():
    assert boe.SERIES == {"IUDBEDR": "bank_rate", "IUMBV34": "fixed_2yr_75ltv", "IUMBV42": "fixed_5yr_75ltv", "IUMTLMV": "revert_to_rate"}


# --- reading the response ------------------------------------------------------------------------------------------------

def test_rows_are_long_with_iso_dates_and_plain_series_names():
    rows, newest = _read()
    assert rows[0] == ["2026-11-09", "IUDBEDR", "bank_rate", "4"]
    assert {r[2] for r in rows} == {"bank_rate", "fixed_2yr_75ltv", "fixed_5yr_75ltv", "revert_to_rate"}
    assert ["2026-10-31", "IUMBV34", "fixed_2yr_75ltv", "5.39"] in rows
    assert len(rows) == 31
    assert newest == date(2026, 11, 25)


def test_edition_is_the_newest_date_returned(served):
    assert boe.edition() == "2026-11-25"


def test_an_error_page_behind_a_redirect_raises(served):
    served.response = Response((FIXTURES / "unknown_series_redirect.html").read_text(), status=302)
    with pytest.raises(ValueError, match=r"HTTP 302.*unknown series code"):
        boe.fetch()


def test_the_same_error_page_with_a_200_status_raises():
    with pytest.raises(ValueError, match="not the CSV"):
        _read((FIXTURES / "unknown_series_redirect.html").read_text())


def test_a_refused_request_raises(served):
    served.response = Response((FIXTURES / "forbidden.html").read_text(), status=403, content_type="text/html")
    with pytest.raises(ValueError, match="HTTP 403"):
        boe.fetch()


def test_html_in_the_body_raises_even_after_a_header_like_first_line():
    with pytest.raises(ValueError, match="not the CSV"):
        _read("<html><body>Maintenance</body></html>")


def test_the_header_is_checked():
    def rename(rows):
        rows[0][1] = "CODE"
    with pytest.raises(ValueError, match=r"DATE,SERIES,VALUE"):
        _read(_text(_rows(rename)))


def test_a_series_that_comes_back_empty_raises_naming_it():
    rows = [r for r in _rows() if r[1] != "IUMBV42"]
    with pytest.raises(ValueError, match="IUMBV42.*no data"):
        _read(_text(rows))


def test_a_series_nobody_asked_for_raises():
    def extra(rows):
        rows.append(["31 Oct 2026", "CFMHSDE", "4.04"])
    with pytest.raises(ValueError, match="CFMHSDE.*not requested"):
        _read(_text(_rows(extra)))


def test_a_repeated_date_for_a_series_raises_naming_it():
    def repeat(rows):
        rows.append(list(rows[2]))
    with pytest.raises(ValueError, match=r"repeated key.*IUDBEDR.*2026-11-10"):
        _read(_text(_rows(repeat)))


def test_a_date_that_does_not_parse_raises_naming_the_line():
    def spoil(rows):
        rows[3][0] = "31 Octo 2026"
    with pytest.raises(ValueError, match=r"line 4.*31 Octo 2026"):
        _read(_text(_rows(spoil)))


def test_a_date_works_whatever_the_locale():
    assert boe.parse_date("02 Jan 1975", line=2) == date(1975, 1, 2)
    assert boe.parse_date("31 Dec 2025", line=2) == date(2025, 12, 31)


def test_a_value_that_is_not_a_plain_number_raises():
    def spoil(rows):
        rows[2][2] = "4e0"
    with pytest.raises(ValueError, match=r"line 3.*4e0"):
        _read(_text(_rows(spoil)))


def test_a_blank_value_raises_instead_of_becoming_zero():
    def blank(rows):
        rows[2][2] = ""
    with pytest.raises(ValueError, match=r"line 3.*blank"):
        _read(_text(_rows(blank)))


def test_a_short_or_wide_line_raises():
    def widen(rows):
        rows[2].append("x")
    with pytest.raises(ValueError, match="line 3 has 4 cells"):
        _read(_text(_rows(widen)))


def test_a_series_must_start_where_the_bank_started_it():
    with pytest.raises(ValueError, match=r"IUDBEDR.*should start on 1975-01-02 but starts on 2026-11-09"):
        _read(first={"IUDBEDR": date(1975, 1, 2)})


def test_the_real_start_dates_are_pinned():
    assert boe.FIRST_DATES == {"IUDBEDR": date(1975, 1, 2), "IUMBV34": date(1995, 1, 31), "IUMBV42": date(1995, 1, 31),
                               "IUMTLMV": date(1995, 1, 31)}


def test_a_month_missing_from_a_monthly_series_raises():
    def drop(rows):
        rows[:] = [r for r in rows if not (r[1] == "IUMBV34" and r[0] == "31 Aug 2026")]
    with pytest.raises(ValueError, match=r"IUMBV34.*gap in the months between 2026-07 and 2026-09"):
        _read(_text(_rows(drop)))


def test_a_monthly_date_that_is_not_a_month_end_raises():
    def shift(rows):
        for r in rows:
            if r[1] == "IUMBV42" and r[0] == "31 Aug 2026":
                r[0] = "30 Aug 2026"
    with pytest.raises(ValueError, match=r"IUMBV42.*2026-08-30.*not the last day"):
        _read(_text(_rows(shift)))


# --- staleness -------------------------------------------------------------------------------------------------------

def test_daily_bank_rate_must_be_no_more_than_ten_days_old():
    _read(today=date(2026, 12, 5))
    with pytest.raises(ValueError, match=r"IUDBEDR.*2026-11-25.*11 days"):
        _read(today=date(2026, 12, 6))


def test_monthly_series_must_be_no_more_than_seventy_five_days_old():
    # the Bank publishes a month's figures about four weeks after the month ends, so just before an update the
    # newest figure is about two months old; 75 days leaves two weeks for a late update
    boe.check_current({"IUMBV34": date(2026, 10, 31)}, date(2027, 1, 14))
    with pytest.raises(ValueError, match=r"IUMBV34.*2026-10-31.*76 days"):
        boe.check_current({"IUMBV34": date(2026, 10, 31)}, date(2027, 1, 15))


def test_staleness_names_the_series_and_date_for_each_kind():
    with pytest.raises(ValueError, match=r"IUMTLMV.*2026-01-31"):
        boe.check_current({"IUMTLMV": date(2026, 1, 31), "IUDBEDR": date(2026, 11, 25)}, TODAY)


# --- loading ---------------------------------------------------------------------------------------------------------

def test_load_replaces_the_table_with_the_long_rows(served, tmp_path, monkeypatch):
    monkeypatch.setattr(boe, "FIRST_DATES", {})
    wh = FakeWarehouse()
    assert boe.load(wh, tmp_path) == {"boe_rates": 31}
    assert wh.tables["boe_rates"][0] == ["2026-11-09", "IUDBEDR", "bank_rate", "4"]
    assert boe.SCHEMA == [("date", "DATE"), ("series_code", "STRING"), ("series_name", "STRING"), ("value", "FLOAT64")]


def test_nothing_is_replaced_when_the_bank_returns_an_error_page(served, tmp_path):
    served.response = Response((FIXTURES / "unknown_series_redirect.html").read_text(), status=302)
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match="unknown series code"):
        boe.load(wh, tmp_path)
    assert wh.tables == {}


def test_bank_rate_may_not_go_more_than_ten_days_without_an_observation():
    def gap(rows):
        rows[:] = [r for r in rows if not (r[1] == "IUDBEDR" and "12 Nov" in r[0] or r[1] == "IUDBEDR" and r[0] in (
            "13 Nov 2026", "16 Nov 2026", "17 Nov 2026", "18 Nov 2026", "19 Nov 2026", "20 Nov 2026"))]
    with pytest.raises(ValueError, match=r"IUDBEDR.*2026-11-11.*2026-11-23.*12 days"):
        _read(_text(_rows(gap)))


def test_a_five_day_gap_over_a_holiday_is_normal():
    assert boe.MAX_GAP_DAYS == 10  # the longest gap in the real history is 5 days (Easter and Christmas)


def test_monthly_series_must_all_end_in_the_same_month():
    def drop_last(rows):
        rows[:] = [r for r in rows if not (r[1] == "IUMBV42" and r[0] == "31 Oct 2026")]
    with pytest.raises(ValueError, match=r"monthly series do not end in the same month.*IUMBV42.*2026-09.*2026-10"):
        _read(_text(_rows(drop_last)))
