"""Northern Ireland house price statistics and new dwelling starts and completions."""

import pytest

from loaders.sources import ni_councils
from loaders.sources import ni_house_prices as prices
from loaders.sources import ni_new_dwellings as dwellings
from tests.loaders.fakes import FakeWarehouse

HEADER = ",".join(prices.HEADER)


def _prices(name="BELFAST", years=(2005, 2006), row=None):
    lines = [HEADER]
    for year in years:
        lines.append(row or f'"{name}",{year},All Sales,5837,20000,80000,110000,127821,147500,1625000')
    return "\n".join(lines) + "\n"


def test_prices_code_the_council_and_keep_every_figure():
    rows = prices.parse(_prices(), where="Belfast")
    assert rows[0] == ["N09000003", "Belfast", "2005", "5837", "20000", "80000", "110000", "127821", "147500",
                       "1625000"]


def test_prices_out_of_order_raise():
    row = '"BELFAST",2005,All Sales,10,20000,80000,70000,127821,147500,1625000'
    with pytest.raises(ValueError, match="prices out of order"):
        prices.parse(_prices(row=row, years=(2005,)), where="Belfast")


def test_prices_only_all_sales():
    row = '"BELFAST",2005,New Dwellings,10,20000,80000,110000,127821,147500,1625000'
    with pytest.raises(ValueError, match="Type is 'New Dwellings'"):
        prices.parse(_prices(row=row, years=(2005,)), where="Belfast")


def test_prices_every_council_over_the_same_years():
    rows = []
    for name in ni_councils.CODES:
        rows += prices.parse(_prices(name=name.upper()), where=name)
    prices.check(rows)
    with pytest.raises(ValueError, match="10 councils, expected 11"):
        prices.check([r for r in rows if r[0] != "N09000003"])
    with pytest.raises(ValueError, match="different years"):
        prices.check([r for r in rows if not (r[0] == "N09000003" and r[2] == "2006")])


def test_prices_pick_the_eleven_all_sales_files():
    resources = [{"name": f"All Sales in {name} Council", "url": name, "last_modified": "2025-08-22T10:00:00"}
                 for name in ni_councils.CODES]
    resources.append({"name": "Rural Property Sales in Belfast Council", "url": "x", "last_modified": "2026"})
    assert [f["url"] for f in prices.files(resources)] == list(ni_councils.CODES)


def _dwellings(stage, quarters=("Q2 2015", "Q3 2015"), total_extra=0):
    lines = ["Quarter Year," + ",".join(quarters)]
    for name in ni_councils.CODES:
        lines.append(f'"{name}",' + ",".join("10" for _ in quarters))
    lines.append(f"Total new dwelling {stage}," + ",".join(str(110 + total_extra) for _ in quarters))
    return "\n".join(lines) + "\n"


def test_dwellings_are_long_coded_and_the_total_is_dropped():
    rows = dwellings.parse(_dwellings("starts"), stage="starts")
    assert len(rows) == 22
    assert rows[0] == ["N09000001", "Antrim and Newtownabbey", "2015-04-01", "starts", "10"]
    assert all(not r[1].lower().startswith("total") for r in rows)


def test_dwellings_councils_must_add_up_to_the_total():
    with pytest.raises(ValueError, match="councils add up to 110, the total row is 111"):
        dwellings.parse(_dwellings("starts", total_extra=1), stage="starts")


def test_dwellings_start_in_q2_2015_without_a_gap():
    with pytest.raises(ValueError, match="gap in the quarters"):
        dwellings.parse(_dwellings("starts", quarters=("Q2 2015", "Q4 2015")), stage="starts")
    with pytest.raises(ValueError, match="should start at Q2 2015"):
        dwellings.parse(_dwellings("starts", quarters=("Q3 2015",)), stage="starts")


def test_dwellings_files_must_end_on_the_same_quarter():
    rows = dwellings.parse(_dwellings("starts"), stage="starts")
    rows += dwellings.parse(_dwellings("completions", quarters=("Q2 2015",)), stage="completions")
    with pytest.raises(ValueError, match="end on different quarters"):
        dwellings.check(rows)


def test_dwellings_load(monkeypatch, tmp_path):
    monkeypatch.setattr(dwellings, "_file", lambda stage: {"url": stage, "last_modified": "2025-11-26"})
    monkeypatch.setattr(dwellings.portals, "get_text", lambda url: _dwellings(url))
    assert dwellings.load(FakeWarehouse(), tmp_path) == {"ni_new_dwellings": 44}
