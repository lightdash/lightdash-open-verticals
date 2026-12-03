import pytest

from loaders.sources.ons_retail_pounds import check_newest_month, parse_sheet, published_date

# The summary sheet: a row of codes and a row of units sit under the header, and two share columns sit among the sectors.
WEEKLY_ROWS = [
    ("ValNSAW: VALUE NON-SEASONALLY ADJUSTED", None),
    ("Source: Retail Sales Index", None),
    ("Number of Weeks [Note 2]", "Time Period", "All retailing including automotive fuel", "Month as a % of Total",
     "Non-specialised stores [Note 1]", "Total Annual Sales for All Retailing including automotive fuel"),
    (None, "Agg/SIC", "AGG21", None, "47.19", None),
    (None, "Units", "£thousands", None, "£thousands", None),
    (5, "1986JAN", None, None, 163708.6, None),
    (4, "2025NOV", 12000000.5, 9.1, 900000, None),
    (5, "2025DEC", 13500000, 12.4, 1250000.25, "TOTAL SALES IN 2025 £000s"),
]

# The detailed sheet: no codes or units rows, data starts straight under the header.
DETAILED_ROWS = [
    ("ValNSAWD: detailed", None),
    ("Number of Weeks [Note 2]", "Time Period", "Specialist Food Stores", "Automotive fuel"),
    (5, "1986JAN", 152125, None),
    (4, "1986FEB", 156646, "[x]"),
]


def test_weekly_sheet_carries_weeks_codes_and_strips_notes():
    rows = parse_sheet(WEEKLY_ROWS, "ValNSAW")
    assert ["ValNSAW", "Non-specialised stores", "47.19", "1986JAN", "1986-01-01", "5", "163708.6"] in rows
    assert ["ValNSAW", "All retailing including automotive fuel", "AGG21", "2025DEC", "2025-12-01", "5", "13500000"] in rows


def test_share_and_annual_columns_are_dropped():
    sectors = {r[1] for r in parse_sheet(WEEKLY_ROWS, "ValNSAW")}
    assert sectors == {"All retailing including automotive fuel", "Non-specialised stores"}


def test_detailed_sheet_without_a_codes_row_loads_with_blank_codes():
    rows = parse_sheet(DETAILED_ROWS, "ValNSAWD")
    assert rows == [
        ["ValNSAWD", "Specialist Food Stores", "", "1986JAN", "1986-01-01", "5", "152125"],
        ["ValNSAWD", "Specialist Food Stores", "", "1986FEB", "1986-02-01", "4", "156646"],
    ]


def test_sheet_without_a_time_period_header_fails():
    with pytest.raises(ValueError, match="Time Period"):
        parse_sheet([("a", "b")], "ValNSAW")


def test_text_in_a_value_cell_fails():
    bad = DETAILED_ROWS[:3] + [(4, "1986FEB", "about 150000", None)]
    with pytest.raises(ValueError, match="not a plain number"):
        parse_sheet(bad, "ValNSAWD")


def test_month_without_a_week_count_fails():
    bad = DETAILED_ROWS[:2] + [(None, "1986JAN", 152125, None)]
    with pytest.raises(ValueError, match="number of weeks"):
        parse_sheet(bad, "ValNSAWD")


def test_published_date_is_read_from_the_cover_sheet():
    cover = [("Data tables",), ("Publication Dates",), ("This spreadsheet was published at 7.00am 20 November 2026",)]
    assert published_date(cover) == "2026-11-20"


def test_cover_sheet_without_a_date_fails():
    with pytest.raises(ValueError, match="publication date"):
        published_date([("Data tables",)])


def test_workbook_whose_newest_month_is_old_for_its_publication_date_fails():
    rows = [["ValNSAWD", "Specialist Food Stores", "", "2026JUN", "2026-06-01", "4", "1"]]
    with pytest.raises(ValueError, match="before the release date 2026-11-20"):
        check_newest_month(rows, "2026-11-20")


def test_workbook_published_the_month_after_its_newest_month_passes():
    rows = [["ValNSAWD", "Specialist Food Stores", "", "2026SEP", "2026-09-01", "4", "1"],
            ["ValNSAWD", "Specialist Food Stores", "", "2026OCT", "2026-10-01", "5", "1"]]
    check_newest_month(rows, "2026-11-20")
