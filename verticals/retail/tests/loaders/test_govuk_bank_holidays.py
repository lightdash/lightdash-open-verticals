import pytest

from loaders.sources.govuk_bank_holidays import parse


def division(*events):
    return {"division": "x", "events": [{"title": t, "date": d, "notes": n, "bunting": True} for t, d, n in events]}


def all_three(**overrides):
    body = {"england-and-wales": division(("Christmas Day", "2026-12-25", ""), ("Boxing Day", "2026-12-28", "Substitute day")),
            "scotland": division(("St Andrew’s Day", "2026-11-30", "")),
            "northern-ireland": division(("St Patrick’s Day", "2026-03-17", ""))}
    body.update(overrides)
    return body


def test_each_division_and_holiday_becomes_a_row():
    rows = parse(all_three(), minimum_per_division=1)
    assert ["England and Wales", "2026-12-28", "Boxing Day", "Substitute day"] in rows
    assert ["Scotland", "2026-11-30", "St Andrew’s Day", ""] in rows
    assert ["Northern Ireland", "2026-03-17", "St Patrick’s Day", ""] in rows


def test_a_short_division_fails():
    with pytest.raises(ValueError, match="scotland: only 1"):
        parse(all_three(), minimum_per_division=2)


def test_a_missing_division_fails():
    body = all_three()
    del body["scotland"]
    with pytest.raises(ValueError, match="scotland"):
        parse(body, minimum_per_division=1)
