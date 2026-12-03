from datetime import datetime

import pytest

from loaders.sources.ons_retail_footfall import check_newest_week, latest_file, parse_sheet

HEADER_ROWS = [("Table 1: Weekly retail footfall by region",), ("This worksheet contains one table.",), ("Back to Notes",), ("Back to Contents",)]


def region_sheet(*weeks):
    rows = list(HEADER_ROWS) + [("Week Ending", "UK total", "London", "Northern Ireland")]
    rows += [(week, 100.5, 118.25, "[x]") for week in weeks]
    return rows


def test_sheet_becomes_one_row_per_series_and_week():
    rows = parse_sheet(region_sheet(datetime(2026, 11, 22), datetime(2026, 11, 29)), "region")
    assert ["region", "UK total", "2026-11-22", "100.5"] in rows
    assert ["region", "London", "2026-11-29", "118.25"] in rows


def test_unavailable_cells_are_left_out():
    rows = parse_sheet(region_sheet(datetime(2026, 11, 22)), "region")
    assert not [r for r in rows if r[1] == "Northern Ireland"]


def test_weeks_must_end_on_a_sunday():
    with pytest.raises(ValueError, match="Sunday"):
        parse_sheet(region_sheet(datetime(2026, 11, 21)), "region")


def test_sheet_without_a_week_ending_header_fails():
    with pytest.raises(ValueError, match="Week Ending"):
        parse_sheet(list(HEADER_ROWS) + [(datetime(2026, 11, 22), 1)], "region")


def test_text_in_a_value_cell_fails():
    rows = list(HEADER_ROWS) + [("Week Ending", "UK total"), (datetime(2026, 11, 22), "n/a")]
    with pytest.raises(ValueError, match="not a plain number"):
        parse_sheet(rows, "region")


def test_newest_week_long_before_publication_fails():
    with pytest.raises(ValueError, match="before the publication date"):
        check_newest_week(["2026-09-27"], "2026-11-26")


def test_newest_week_shortly_before_publication_passes():
    check_newest_week(["2026-11-22"], "2026-11-26")


def test_latest_file_is_the_newest_dated_file():
    html = """
    <a href="/file?uri=/economy/x/ukretailfootfall/19november2026/ukretailfootfalldataset191126.xlsx">a</a>
    <a href="/file?uri=/economy/x/ukretailfootfall/26november2026/ukretailfootfalldataset261126.xlsx">b</a>
    <a href="/file?uri=/economy/x/ukretailfootfall/29october202/ukretailfootfalldataset291026.xlsx">c</a>
    """
    url, edition = latest_file(html)
    assert url == "https://www.ons.gov.uk/file?uri=/economy/x/ukretailfootfall/26november2026/ukretailfootfalldataset261126.xlsx"
    assert edition == "2026-11-26"


def test_page_without_a_file_fails():
    with pytest.raises(ValueError, match="no dataset file"):
        latest_file("<html></html>")
