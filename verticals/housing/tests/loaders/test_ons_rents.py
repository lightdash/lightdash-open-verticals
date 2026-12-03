import csv
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from loaders.sources import ons, ons_rents
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "ons" / "ons_rents_sample.xlsx"
FIXTURE_DATA_ROWS = 29  # 27 from the top of the sheet, plus two Northern Ireland rows with no area code


def test_raw_names_are_the_sheet_headers_lower_cased_with_underscores():
    assert ons_rents.COLUMNS[:9] == [
        "time_period", "area_code", "area_name", "region_or_country_name",
        "index", "monthly_change", "annual_change", "rental_price", "index_one_bed"]
    assert ons_rents.COLUMNS[-1] == "rental_price_flat_maisonette"
    assert len(ons_rents.COLUMNS) == 40


def test_schema_keeps_labels_and_month_as_strings_and_measures_as_floats():
    schema = dict(ons_rents.SCHEMA)
    assert [schema[c] for c in ons_rents.COLUMNS[:4]] == ["STRING"] * 4
    assert {schema[c] for c in ons_rents.COLUMNS[4:]} == {"FLOAT64"}


def test_the_file_is_written_with_a_header_and_every_fixture_row(tmp_path):
    out = ons_rents.convert(FIXTURE, tmp_path / "ons_rents.csv")
    with out.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == ons_rents.COLUMNS
    assert len(rows) - 1 == FIXTURE_DATA_ROWS
    assert rows[1][:4] == ["2015-01-01", "K02000001", "United Kingdom", ""]
    assert all(len(r) == 40 for r in rows)


def test_missing_markers_become_empty_never_zero(tmp_path):
    out = ons_rents.convert(FIXTURE, tmp_path / "ons_rents.csv")
    with out.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    first = dict(zip(rows[0], rows[1]))
    assert first["monthly_change"] == "" and first["annual_change"] == ""
    assert first["rental_price"] == "910"
    assert "[x]" not in Path(out).read_text() and "[z]" not in Path(out).read_text()


def test_northern_ireland_rows_with_no_area_code_are_kept(tmp_path):
    out = ons_rents.convert(FIXTURE, tmp_path / "ons_rents.csv")
    with out.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))[1:]
    assert sum(1 for r in rows if r[1] == "") == 2


def _altered(tmp_path, cell, value, sheet="Table 1"):
    book = load_workbook(FIXTURE)
    book[sheet][cell] = value
    target = tmp_path / "altered.xlsx"
    book.save(target)
    return target


def test_an_altered_header_cell_raises_naming_sheet_and_cell(tmp_path):
    file = _altered(tmp_path, "H3", "Average rent")
    with pytest.raises(ValueError, match=r"Table 1: expected 'Rental price' at H3, found 'Average rent'"):
        ons_rents.convert(file, tmp_path / "out.csv")


def test_an_extra_header_column_raises(tmp_path):
    file = _altered(tmp_path, "AO3", "Index new build")
    with pytest.raises(ValueError, match="AO3"):
        ons_rents.convert(file, tmp_path / "out.csv")


def test_a_missing_sheet_raises(tmp_path):
    book = load_workbook(FIXTURE)
    book["Table 1"].title = "Table 2"
    book.save(tmp_path / "renamed.xlsx")
    with pytest.raises(ValueError, match="no sheet 'Table 1'"):
        ons_rents.convert(tmp_path / "renamed.xlsx", tmp_path / "out.csv")


def test_excel_date_serials_and_dates_become_the_first_of_the_month():
    assert ons.month_text(date(2026, 10, 1), where="Table 1 A4") == "2026-10-01"
    assert ons.month_text(datetime(2026, 10, 1), where="Table 1 A4") == "2026-10-01"
    assert ons.month_text(46296.0, where="Table 1 A4") == "2026-10-01"  # Excel serial for 1 October 2026


def test_a_date_that_is_not_the_first_of_the_month_raises():
    with pytest.raises(ValueError, match="Table 1 A9.*not the first of a month"):
        ons.month_text(date(2026, 10, 15), where="Table 1 A9")


def test_text_where_a_month_should_be_raises():
    with pytest.raises(ValueError, match="Table 1 A9"):
        ons.month_text("Oct 2026", where="Table 1 A9")


def test_edition_is_the_ons_release_date(monkeypatch):
    monkeypatch.setattr(ons_rents.ons, "release_date", lambda path: "2026-11-18" if path == ons_rents.DATASET else "")
    assert ons_rents.edition() == "2026-11-18"


def test_load_downloads_the_current_file_and_replaces_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(ons_rents.ons, "current_file_url", lambda path: "https://example.test/rents.xlsx")
    fetched = []

    def download(url, target, **kwargs):
        fetched.append(url)
        target.write_bytes(FIXTURE.read_bytes())
        return target

    monkeypatch.setattr(ons_rents.http, "download", download)
    monkeypatch.setattr(ons_rents.ons, "release_date", lambda path: "2026-11-18")
    checked = []
    monkeypatch.setattr(ons_rents, "check_window", lambda rows, *, released: checked.append(released))
    wh = FakeWarehouse()
    assert ons_rents.load(wh, tmp_path) == {"ons_rents": FIXTURE_DATA_ROWS}
    assert checked == ["2026-11-18"]
    assert fetched == ["https://example.test/rents.xlsx"]
    assert len(wh.tables["ons_rents"]) == FIXTURE_DATA_ROWS


# fix round 1

def _months(first, count):
    year, month = first
    out = []
    for _ in range(count):
        out.append(f"{year:04d}-{month:02d}-01")
        year, month = (year, month + 1) if month < 12 else (year + 1, 1)
    return out


def _rows(months, area="E06000001"):
    return [[m, area, "Hartlepool"] + [""] * 37 for m in months]


def test_stale_data_raises_naming_both_dates():
    rows = _rows(_months((2015, 1), 120))  # newest month is 2024-12
    with pytest.raises(ValueError, match=r"2024-12-01.*2026-11-18"):
        ons_rents.check_window(rows, released="2026-11-18")


def test_data_three_months_behind_the_release_is_accepted():
    ons_rents.check_window(_rows(_months((2015, 1), 140)), released="2026-11-18")


def test_a_gap_in_the_months_raises():
    months = _months((2015, 1), 12) + _months((2016, 2), 100)
    with pytest.raises(ValueError, match="gap.*2015-12-01.*2016-02-01"):
        ons_rents.check_window(_rows(months), released="2024-06-18")


def test_a_series_that_does_not_start_in_january_2015_raises():
    with pytest.raises(ValueError, match="2015-01-01.*2015-03-01"):
        ons_rents.check_window(_rows(_months((2015, 3), 130)), released="2026-01-18")


def test_a_repeated_month_area_and_name_raises_naming_the_key(tmp_path):
    rows = _rows(["2015-01-01", "2015-02-01", "2015-01-01"])
    with pytest.raises(ValueError, match=r"repeated.*2015-01-01.*E06000001.*Hartlepool"):
        ons.check_unique(rows)


def test_rows_with_no_code_are_told_apart_by_name():
    rows = [["2015-01-01", "", "South West NI BRMA"], ["2015-01-01", "", "North NI BRMA"]]
    ons.check_unique(rows)


def test_convert_with_a_release_date_checks_freshness(tmp_path):
    with pytest.raises(ValueError, match="newest month"):
        ons_rents.convert(FIXTURE, tmp_path / "o.csv", released="2026-11-18")


def test_a_value_beyond_the_header_width_raises_naming_the_row(tmp_path):
    book = load_workbook(FIXTURE)
    book["Table 1"]["AO10"] = "stray note"
    book.save(tmp_path / "wide.xlsx")
    with pytest.raises(ValueError, match="Table 1 row 10"):
        ons_rents.convert(tmp_path / "wide.xlsx", tmp_path / "o.csv")


def test_a_fractional_date_serial_raises():
    with pytest.raises(ValueError, match="Table 1 A4.*whole"):
        ons.month_text(46296.5, where="Table 1 A4")
