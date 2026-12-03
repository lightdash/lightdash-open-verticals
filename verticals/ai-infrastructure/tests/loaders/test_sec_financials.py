import pytest

from loaders.sources.sec_financials import check_companies, parse


def fact(start, end, val, form="10-Q", filed="2026-07-30"):
    return {"start": start, "end": end, "val": val, "form": form, "filed": filed, "accn": "0001", "fy": 2026, "fp": "Q2"}


PAYLOAD = {"facts": {"us-gaap": {
    "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [
        fact("2026-01-01", "2026-06-30", 50_000_000_000),
        fact("2026-01-01", "2026-06-30", 1, form="8-K"),
        {"end": "2026-06-30", "val": 7, "form": "10-Q", "filed": "2026-07-30", "accn": "0001"},
    ]}},
    "Revenues": {"units": {"USD": [fact("2026-04-01", "2026-06-30", 90_000_000_000.0)]}},
}}}


def test_only_filings_with_a_period_are_kept():
    rows = parse("MSFT", "Microsoft", PAYLOAD)
    assert len(rows) == 2
    assert rows[0][:8] == ["MSFT", "Microsoft", "capital_spending", "PaymentsToAcquirePropertyPlantAndEquipment", 1,
                           "2026-01-01", "2026-06-30", 50_000_000_000]


def test_the_second_tag_ranks_second_and_whole_floats_become_integers():
    revenue = [r for r in parse("MSFT", "Microsoft", PAYLOAD) if r[2] == "revenue"][0]
    assert revenue[4] == 2 and revenue[7] == 90_000_000_000 and isinstance(revenue[7], int)


def test_a_fraction_of_a_dollar_stops_the_load():
    payload = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [fact("2026-04-01", "2026-06-30", 1.5)]}}}}}
    with pytest.raises(ValueError, match="whole dollars"):
        parse("MSFT", "Microsoft", payload)


def test_a_company_with_no_figures_stops_the_load():
    with pytest.raises(ValueError, match="no figures for"):
        check_companies(parse("MSFT", "Microsoft", PAYLOAD))
