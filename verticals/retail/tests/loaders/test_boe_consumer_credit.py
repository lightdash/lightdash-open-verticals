from datetime import date

import pytest

from loaders.sources.boe_consumer_credit import SERIES, check_fresh, parse


def csv_for(*lines, codes=tuple(SERIES)):
    """An IADB `DATE,SERIES,VALUE` CSV with the given lines, plus one month for every other series."""
    body = ["DATE,SERIES,VALUE", *lines]
    named = {line.split(",")[1] for line in lines}
    body += [f"31 Oct 2026,{code},1" for code in codes if code not in named]
    return "\n".join(body) + "\n"


def test_rows_carry_the_series_meaning_and_the_first_of_the_month():
    rows = parse(csv_for("30 Sep 2026,LPMVZRJ,83614", "31 Oct 2026,LPMVZRJ,84112"), minimum_months=1)
    assert ["LPMVZRJ", "Credit cards", "Amount owed", "Seasonally adjusted", "2026-09-01", "83614"] in rows
    assert ["LPMVZRJ", "Credit cards", "Amount owed", "Seasonally adjusted", "2026-10-01", "84112"] in rows


def test_negative_net_lending_is_kept():
    rows = parse(csv_for("31 Jan 2026,LPMVZQS,-1250"), minimum_months=1)
    assert ["LPMVZQS", "Credit cards", "Net lending", "Not seasonally adjusted", "2026-01-01", "-1250"] in rows


def test_an_error_page_fails():
    with pytest.raises(ValueError, match="DATE,SERIES,VALUE"):
        parse("<!DOCTYPE html><html>Error</html>")


def test_a_missing_series_fails():
    text = csv_for(codes=tuple(SERIES)[1:])
    with pytest.raises(ValueError, match="LPMVZRJ"):
        parse(text, minimum_months=1)


def test_an_unknown_series_fails():
    with pytest.raises(ValueError, match="unexpected series"):
        parse(csv_for("31 Oct 2026,XXXXXXX,1"), minimum_months=1)


def test_text_in_a_value_fails():
    with pytest.raises(ValueError, match="not a plain number"):
        parse(csv_for("31 Oct 2026,LPMVZRJ,n/a"), minimum_months=1)


def test_a_repeated_month_fails():
    with pytest.raises(ValueError):
        parse(csv_for("31 Oct 2026,LPMVZRJ,1", "31 Oct 2026,LPMVZRJ,2"), minimum_months=1)


def test_a_stale_newest_month_fails():
    rows = [["LPMVZRJ", "Credit cards", "Amount owed", "Seasonally adjusted", "2026-01-01", "1"]]
    check_fresh(rows, date(2026, 4, 15))
    with pytest.raises(ValueError, match="stuck"):
        check_fresh(rows, date(2026, 7, 1))
