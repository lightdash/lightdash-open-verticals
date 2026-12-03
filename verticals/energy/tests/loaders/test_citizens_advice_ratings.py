from datetime import date

import pytest

from loaders.sources import citizens_advice_ratings as ca

SUPPLIERS = [f"Supplier {i}" for i in range(ca.MINIMUM_SUPPLIERS)]


def _by_supplier(values: dict[str, list[str]], quarters: list[str]) -> str:
    lines = [",".join(["Supplier", *quarters])]
    lines += [",".join([name, *cells]) for name, cells in values.items()]
    return "\n".join(lines) + "\n"


def _by_quarter(values: dict[str, list[str]], suppliers: list[str], tail: str = "Median") -> str:
    lines = [",".join(["Supplier", *suppliers, tail, ""])]
    lines += [",".join([quarter, *cells, "3", "a note"]) for quarter, cells in values.items()]
    return "\n".join(lines) + "\n"


def test_quarter_start():
    assert ca.quarter_start("Q4 2017") == date(2017, 10, 1)
    assert ca.quarter_start("Q1 2026") == date(2026, 1, 1)
    with pytest.raises(ValueError):
        ca.quarter_start("2017 Q4")


def test_parse_reads_supplier_rows_and_skips_the_median():
    values = {name: ["3.5", ""] for name in SUPPLIERS}
    values["Median"] = ["3.5", "3.5"]
    rows = ca.parse("star_rating", _by_supplier(values, ["Q4 2017", "Q1 2018"]) + ",,\n")
    assert len(rows) == ca.MINIMUM_SUPPLIERS
    assert rows[0] == ["star_rating", "Supplier 0", "Q4 2017", "2017-10-01", "3.5"]


def test_parse_reads_quarter_rows_and_skips_dashes_and_notes():
    values = {"Q4 2018": ["120"] * ca.MINIMUM_SUPPLIERS + ["-"]}
    rows = ca.parse("call_wait_seconds", _by_quarter(values, [*SUPPLIERS, "Gone Energy"], tail="Average"))
    assert len(rows) == ca.MINIMUM_SUPPLIERS
    assert rows[0] == ["call_wait_seconds", "Supplier 0", "Q4 2018", "2018-10-01", "120"]


def test_parse_refuses_a_rating_above_five():
    values = {name: ["5.5"] for name in SUPPLIERS}
    with pytest.raises(ValueError, match="outside"):
        ca.parse("star_rating", _by_supplier(values, ["Q4 2017"]))


def test_parse_refuses_too_few_suppliers():
    with pytest.raises(ValueError, match="only 1 suppliers"):
        ca.parse("star_rating", _by_supplier({"Solo": ["3"]}, ["Q4 2017"]))


def test_parse_refuses_text():
    values = {name: ["n/a"] for name in SUPPLIERS}
    with pytest.raises(ValueError, match="not a plain number"):
        ca.parse("complaints_per_10000", _by_supplier(values, ["Q4 2018"]))


def test_find_links_by_chart_title():
    page = "".join(
        f'<a href="https://docs.google.com/spreadsheets/d/e/ID{i}/pubhtml">download our data for &#8216;{title} - Q2 2026&#8217; as a CSV</a>'
        for i, (title, _, _) in enumerate(ca.CHARTS.values())
    )
    links = ca.find_links(page)
    assert links["star_rating"] == "https://docs.google.com/spreadsheets/d/e/ID0/pub?output=csv"
    assert links["complaints_per_10000"] == "https://docs.google.com/spreadsheets/d/e/ID3/pub?output=csv"


def test_find_links_refuses_a_missing_chart():
    with pytest.raises(ValueError, match="no link"):
        ca.find_links("<p>nothing here</p>")
