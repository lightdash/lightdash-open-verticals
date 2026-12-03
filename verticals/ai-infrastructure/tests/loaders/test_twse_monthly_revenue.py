import pytest

from loaders.sources import twse_monthly_revenue
from loaders.sources.twse_monthly_revenue import check_tsmc, months_until, parse_page, roc_year


def row(code, name, revenue):
    return (f"<tr align=right><td align=center>{code}</td><td align=left>{name}</td><td nowrap>   {revenue}</td>"
            "<td nowrap> 1</td><td nowrap> 2</td><td nowrap> 0.5</td><Td nowrap> 1.2</td><td nowrap> 3</td>"
            "<td nowrap> 4</td><td nowrap> 5</td><td align=left>-</td></tr>")


def test_keeps_only_the_listed_companies_with_revenue_in_thousands():
    page = "<table>" + row("2330", "台積電", "586,890,319") + row("2337", "旺宏", "8,413,362") + "</table>"
    assert parse_page(page, 2026, 10) == [["2026-10-01", "2330", "TSMC", 586890319]]


def test_text_revenue_stops_the_load():
    with pytest.raises(ValueError, match="not a whole number"):
        parse_page(row("2330", "台積電", "n/a"), 2026, 10)


def test_taiwan_years_and_months():
    assert roc_year(2026) == 115
    assert months_until((2015, 3)) == [(2015, 1), (2015, 2), (2015, 3)]


def test_tsmc_needs_every_month(monkeypatch):
    monkeypatch.setattr(twse_monthly_revenue, "FIRST_MONTH", (2015, 1))
    rows = [["2015-01-01", "2330", "TSMC", 1], ["2015-02-01", "2330", "TSMC", 1]]
    check_tsmc(rows)
    with pytest.raises(ValueError, match="gap"):
        check_tsmc([rows[0], ["2015-03-01", "2330", "TSMC", 1]])
    with pytest.raises(ValueError, match="no TSMC"):
        check_tsmc([["2015-01-01", "2317", "Foxconn (Hon Hai)", 1]])

