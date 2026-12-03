import pytest

from loaders.sources.ons_revolut_spending import check_newest_day, latest_file, parse_sheet, published_date

HEADER_ROWS = [("Table 1: Daily card spending by sector",), ("This worksheet contains one table.",), ("Back to Notes",), ("Back to Contents",)]


def sector_sheet(*days):
    rows = list(HEADER_ROWS) + [("Date", "Total", "Groceries", "Shopping")]
    rows += [(day, 100.5, 90, "[x]") for day in days]
    return rows


def test_sheet_becomes_one_row_per_series_and_day():
    rows = parse_sheet(sector_sheet("1 Nov 2025", "2 Nov 2025"), "category")
    assert ["category", "Total", "2025-11-01", "100.5"] in rows
    assert ["category", "Groceries", "2025-11-02", "90"] in rows


def test_unavailable_cells_are_left_out():
    rows = parse_sheet(sector_sheet("1 Nov 2025"), "category")
    assert not [r for r in rows if r[1] == "Shopping"]


def test_sheet_without_a_date_header_fails():
    with pytest.raises(ValueError, match="Date"):
        parse_sheet(list(HEADER_ROWS) + [("1 Nov 2025", 1)], "category")


def test_text_in_a_value_cell_fails():
    rows = list(HEADER_ROWS) + [("Date", "Total"), ("1 Nov 2025", "n/a")]
    with pytest.raises(ValueError, match="not a plain number"):
        parse_sheet(rows, "category")


def test_publication_date_is_read_from_the_cover():
    cover = [("UK Spending on Revolut Debit Cards",), ("Date of publication: 26 November 2026",)]
    assert published_date(cover) == "2026-11-26"


def test_newest_day_long_before_publication_fails():
    with pytest.raises(ValueError, match="before the publication date"):
        check_newest_day(["2026-09-30"], "2026-11-26")


def test_newest_day_shortly_before_publication_passes():
    check_newest_day(["2026-11-15"], "2026-11-26")


def test_latest_file_is_the_newest_edition_not_a_previous_version():
    html = """
    <a href="/file?uri=/economy/x/revolutspendingondebitcards/2025/revolutspendingondebitcardsdataset271125.xlsx">2025</a>
    <a href="/file?uri=/economy/x/revolutspendingondebitcards/2026/previous/v26/revolutspendingondebitcardsdataset301126.xlsx">old</a>
    <a href="/file?uri=/economy/x/revolutspendingondebitcards/2026/revolutspendingondebitcardsdataset261126.xlsx">2026</a>
    """
    url, edition = latest_file(html)
    assert url == "https://www.ons.gov.uk/file?uri=/economy/x/revolutspendingondebitcards/2026/revolutspendingondebitcardsdataset261126.xlsx"
    assert edition == "2026-11-26"


def test_page_without_a_file_fails():
    with pytest.raises(ValueError, match="no dataset file"):
        latest_file("<html></html>")
