from datetime import date

import pytest

from loaders.sources.census_construction import check_months, clean_heading, combine, parse_month, read_sheet

HEADINGS = ("Date", "Total\n_x000D_Private Construction1", "Data center", "Electric", "Computer/ electronic/ electrical")


def sheet(*months):
    return [("Title",), (None,), HEADINGS, *months, ("Source: US Census Bureau",)]


@pytest.mark.parametrize("raw,clean", [
    ("Total\n_x000D_Private Construction1", "Total private construction"),
    ("Residential (inc. Improvements)2", "Residential (inc. Improvements)"),
    ("Computer/ electronic/ electrical", "Computer/electronic/electrical"),
    ("Data center", "Data center"),
])
def test_clean_heading(raw, clean):
    assert clean_heading(raw) == clean


@pytest.mark.parametrize("label,expected", [
    ("Oct-26p", (date(2026, 10, 1), "preliminary")), ("Sep-26r", (date(2026, 9, 1), "revised")),
    ("Jan-93", (date(1993, 1, 1), "")),
])
def test_parse_month(label, expected):
    assert parse_month(label) == expected


def test_read_and_combine_keep_both_measures_and_skip_blanks():
    plain = read_sheet(sheet(("Feb-14r", 100, 10, 20, 5), ("Jan-14", 90, "", 19, 4)))
    rate = read_sheet(sheet(("Feb-14r", 1200, 120, 240, 60), ("Jan-14", 1100, "", 230, 50)))
    rows = combine(plain, rate)
    assert ["2014-02-01", "Data center", 2, 10, 120, "revised"] in rows
    assert not any(r[0] == "2014-01-01" and r[1] == "Data center" for r in rows)


def test_files_with_different_months_stop_the_load():
    with pytest.raises(ValueError, match="different months"):
        combine(read_sheet(sheet(("Feb-14", 1, 1, 1, 1))), read_sheet(sheet(("Jan-14", 1, 1, 1, 1))))


def test_a_missing_data_centre_column_stops_the_load():
    headings = ("Date", "Total Private Construction", "Electric", "Computer/electronic/electrical")
    rows = [headings, ("Jan-14", 1, 1, 1)]
    with pytest.raises(ValueError, match="Data center"):
        combine(read_sheet(rows), read_sheet(rows))


def test_text_in_a_figure_stops_the_load():
    with pytest.raises(ValueError, match="not a whole number"):
        read_sheet(sheet(("Jan-14", 1, "(S)", 1, 1)))


def test_a_gap_in_the_months_stops_the_load():
    with pytest.raises(ValueError, match="gap"):
        check_months([["1993-01-01"], ["1993-03-01"]])
