import csv
from pathlib import Path

import pytest
from openpyxl import load_workbook

from loaders.sources import ons_affordability as aff
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "ons" / "ons_affordability_sample.xlsx"
LOCAL_AUTHORITIES = 4  # Hartlepool, County Durham, Kensington and Chelsea, Newport: real rows from the workbook
REGIONS = 12  # England and Wales, England, Wales and nine English regions: every real row of sheets 1 and 2
AREAS = LOCAL_AUTHORITIES + REGIONS
YEARS = 29  # 1997 to 2025


@pytest.fixture(autouse=True)
def small_fixture(monkeypatch):
    """The fixture holds four authorities, not the 300 the real guard demands."""
    monkeypatch.setattr(aff, "MIN_AUTHORITIES", LOCAL_AUTHORITIES)


def _rows(tmp_path, workbook=FIXTURE):
    out = aff.convert(workbook, tmp_path / "ons_affordability.csv")
    with out.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def _altered(tmp_path, sheet, cell, value):
    book = load_workbook(FIXTURE)
    book[sheet][cell] = value
    target = tmp_path / "altered.xlsx"
    book.save(target)
    return target


def test_raw_columns_are_the_agreed_six():
    assert [c for c, _ in aff.SCHEMA] == ["area_code", "area_name", "measure", "basis", "year", "value"]
    assert dict(aff.SCHEMA)["value"] == "FLOAT64"


def test_every_area_year_and_measure_is_written(tmp_path):
    rows = _rows(tmp_path)
    assert rows[0] == [c for c, _ in aff.SCHEMA]
    assert len(rows) - 1 == AREAS * YEARS * 6
    measures = {r[2] for r in rows[1:]}
    assert measures == {"median_price", "median_earnings", "median_ratio",
                        "lower_quartile_price", "lower_quartile_earnings", "lower_quartile_ratio"}
    assert {r[3] for r in rows[1:]} == {"workplace"}


def test_year_is_the_four_digit_label_whichever_header_style_the_sheet_uses(tmp_path):
    rows = _rows(tmp_path)[1:]
    assert {r[4] for r in rows} == {str(y) for y in range(1997, 2026)}
    price = [r for r in rows if r[2] == "median_price" and r[0] == "E06000001" and r[4] == "1997"]
    earnings = [r for r in rows if r[2] == "median_earnings" and r[0] == "E06000001" and r[4] == "1997"]
    assert price == [["E06000001", "Hartlepool", "median_price", "workplace", "1997", "41500"]]
    assert earnings[0][5] == "15747"


def test_kensington_and_chelsea_median_ratio_for_2025_matches_the_bulletin(tmp_path):
    rows = _rows(tmp_path)[1:]
    (row,) = [r for r in rows if r[0] == "E09000020" and r[2] == "median_ratio" and r[4] == "2025"]
    assert row[5] == "25.22"


def test_the_five_year_average_column_is_not_a_year(tmp_path):
    rows = _rows(tmp_path)[1:]
    assert not any("Average" in c for r in rows for c in r)
    assert len([r for r in rows if r[2] == "median_ratio" and r[0] == "E06000001"]) == YEARS


def test_suppressed_ratios_are_empty_never_zero(tmp_path):
    rows = _rows(tmp_path)[1:]
    durham = [r for r in rows if r[0] == "E06000047" and r[2] == "median_ratio"]
    assert sum(1 for r in durham if r[5] == "") == 6
    assert not any(r[5] in ("0", "0.0") for r in rows)
    assert not any("[x]" in c for r in rows for c in r)


def test_a_year_column_added_on_the_right_is_picked_up(tmp_path):
    book = load_workbook(FIXTURE)
    for sheet in aff.SHEETS:
        ws = book[sheet]
        average = ws.max_column if ws.cell(2, ws.max_column).value == "5-Year Average" else None
        new = average or ws.max_column + 1
        if average:
            ws.cell(2, average + 1).value = "5-Year Average"
        ws.cell(2, new).value = "Year ending Sep 2026" if sheet.endswith("a") else "2026"
        for r in range(3, ws.max_row + 1):
            ws.cell(r, new).value = 2.5
    target = tmp_path / "grown.xlsx"
    book.save(target)
    rows = _rows(tmp_path, target)[1:]
    assert {r[4] for r in rows} == {str(y) for y in range(1997, 2027)}


def test_each_sheet_title_is_checked(tmp_path):
    file = _altered(tmp_path, "6a", "A1", "Table 6a - Upper quartile house price by local authority district")
    with pytest.raises(ValueError, match=r"6a: expected text starting 'Table 6a - Lower quartile house price.*at A1"):
        aff.convert(file, tmp_path / "o.csv")


def test_reordered_sheets_fail_on_the_title(tmp_path):
    book = load_workbook(FIXTURE)
    book["5a"]["A1"], book["5b"]["A1"] = book["5b"]["A1"].value, book["5a"]["A1"].value
    target = tmp_path / "swapped.xlsx"
    book.save(target)
    with pytest.raises(ValueError, match="5a: expected text starting"):
        aff.convert(target, tmp_path / "o.csv")


def test_a_header_cell_is_checked(tmp_path):
    file = _altered(tmp_path, "5b", "C2", "Authority code")
    with pytest.raises(ValueError, match=r"5b: expected 'Local authority code' at C2, found 'Authority code'"):
        aff.convert(file, tmp_path / "o.csv")


def test_an_unknown_extra_header_raises(tmp_path):
    file = _altered(tmp_path, "5c", "AI2", "Notes")
    with pytest.raises(ValueError, match="Notes"):
        aff.convert(file, tmp_path / "o.csv")


def test_a_value_under_a_blank_header_raises_naming_the_row(tmp_path):
    file = _altered(tmp_path, "5b", "AH4", 99)
    with pytest.raises(ValueError, match=r"5b row 4: a value in column AH"):
        aff.convert(file, tmp_path / "o.csv")


def test_a_missing_year_raises_naming_the_gap():
    rows = [["E1", "One", "median_price", "workplace", str(y), "1"] for y in range(1997, 2026) if y != 2010]
    with pytest.raises(ValueError, match="gap.*2009.*2011"):
        aff.check_years(rows, released="2026-03-26")


def test_sheets_that_disagree_on_areas_raise(tmp_path):
    file = _altered(tmp_path, "6c", "C3", "E06000099")
    with pytest.raises(ValueError, match="E06000099"):
        aff.convert(file, tmp_path / "o.csv")


def test_a_repeated_area_raises_naming_the_key(tmp_path, monkeypatch):
    monkeypatch.setattr(aff, "MIN_AUTHORITIES", 3)  # the repeat leaves three distinct authorities
    book = load_workbook(FIXTURE)
    for sheet in aff.SHEETS:
        book[sheet]["C4"] = book[sheet]["C3"].value
        book[sheet]["D4"] = book[sheet]["D3"].value
    target = tmp_path / "dup.xlsx"
    book.save(target)
    with pytest.raises(ValueError, match=r"repeated key.*E06000001.*Hartlepool"):
        aff.convert(target, tmp_path / "o.csv")


def test_a_text_value_raises(tmp_path):
    file = _altered(tmp_path, "5a", "E3", "n/a")
    with pytest.raises(ValueError, match=r"5a E3: 'n/a' is not a plain number"):
        aff.convert(file, tmp_path / "o.csv")


def test_a_footnote_row_below_the_data_raises(tmp_path):
    book = load_workbook(FIXTURE)
    book["5a"]["A7"] = "Source: Office for National Statistics"
    target = tmp_path / "foot.xlsx"
    book.save(target)
    with pytest.raises(ValueError, match=r"5a: row 7 looks like a footnote, not data \('Source: Office for National Statistics'\)"):
        aff.convert(target, tmp_path / "o.csv")


def test_stale_data_raises_naming_both_dates():
    rows = [["E1", "One", "median_price", "workplace", str(y), "1"] for y in range(1997, 2025)]
    with pytest.raises(ValueError, match=r"2024.*2026-03-26"):
        aff.check_years(rows, released="2026-03-26")


def test_the_latest_year_the_publisher_gave_is_accepted():
    rows = [["E1", "One", "median_price", "workplace", str(y), "1"] for y in range(1997, 2026)]
    aff.check_years(rows, released="2026-03-26")


def test_a_series_that_does_not_start_in_1997_raises():
    rows = [["E1", "One", "median_price", "workplace", str(y), "1"] for y in range(1998, 2026)]
    with pytest.raises(ValueError, match="start at 1997.*1998"):
        aff.check_years(rows, released="2026-03-26")


def test_convert_with_a_release_date_checks_the_years(tmp_path):
    with pytest.raises(ValueError, match="newest year"):
        aff.convert(FIXTURE, tmp_path / "o.csv", released="2028-03-26")


def test_edition_is_the_ons_release_date(monkeypatch):
    monkeypatch.setattr(aff.ons, "release_date", lambda path: "2026-03-26" if path == aff.DATASET else "")
    assert aff.edition() == "2026-03-26"


def test_load_downloads_the_current_file_and_replaces_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(aff.ons, "current_file_url", lambda path: "https://example.test/a.xlsx")
    monkeypatch.setattr(aff.ons, "release_date", lambda path: "2026-03-26")

    def download(url, target, **kwargs):
        target.write_bytes(FIXTURE.read_bytes())
        return target

    monkeypatch.setattr(aff.http, "download", download)
    wh = FakeWarehouse()
    assert aff.load(wh, tmp_path) == {"ons_affordability": AREAS * YEARS * 6}
    assert len(wh.tables["ons_affordability"]) == AREAS * YEARS * 6


def test_the_sheet_mapping_is_in_the_docstring():
    for sheet, spec in aff.SHEETS.items():
        assert f"`{sheet}`" in aff.__doc__ and spec.measure in aff.__doc__


# fix round 1

def test_country_and_region_rows_sit_in_the_same_table_with_the_same_columns(tmp_path):
    rows = _rows(tmp_path)[1:]
    codes = {r[0] for r in rows}
    assert {"K04000001", "E92000001", "W92000004", "E12000007", "E12000001"} <= codes
    assert len(rows) == AREAS * YEARS * 6
    assert {r[2] for r in rows if r[0] == "E92000001"} == set(aff.MEASURES)
    assert {r[3] for r in rows} == {"workplace"}


def test_england_median_ratio_for_2025_matches_the_bulletin(tmp_path):
    (row,) = [r for r in _rows(tmp_path)[1:] if r[0] == "E92000001" and r[2] == "median_ratio" and r[4] == "2025"]
    assert row[1] == "England" and row[5] == "7.63"  # the publisher's bulletin gives 7.6


def test_region_rows_have_the_same_year_labels_as_authority_rows(tmp_path):
    rows = _rows(tmp_path)[1:]
    assert {r[4] for r in rows if r[0] == "E12000007"} == {r[4] for r in rows if r[0] == "E09000020"}


def test_a_region_sheet_title_is_checked(tmp_path):
    file = _altered(tmp_path, "2c", "A1", "Table 2c - Ratio of upper quartile house price by country and region")
    with pytest.raises(ValueError, match=r"2c: expected text starting 'Table 2c - Ratio of lower quartile.*at A1"):
        aff.convert(file, tmp_path / "o.csv")


def test_a_region_sheet_header_cell_is_checked(tmp_path):
    file = _altered(tmp_path, "1b", "B2", "Region")
    with pytest.raises(ValueError, match=r"1b: expected 'Name' at B2, found 'Region'"):
        aff.convert(file, tmp_path / "o.csv")


def test_region_sheets_that_disagree_on_areas_raise(tmp_path):
    file = _altered(tmp_path, "2b", "A5", "North West (new)")
    with pytest.raises(ValueError, match="North West"):
        aff.convert(file, tmp_path / "o.csv")


def test_a_region_row_repeated_raises(tmp_path):
    book = load_workbook(FIXTURE)
    for sheet in ("1a", "1b", "1c", "2a", "2b", "2c"):
        book[sheet]["A5"] = book[sheet]["A4"].value
        book[sheet]["B5"] = book[sheet]["B4"].value
    target = tmp_path / "dup.xlsx"
    book.save(target)
    with pytest.raises(ValueError, match=r"repeated key.*E92000001.*England"):
        aff.convert(target, tmp_path / "o.csv")


def test_too_few_local_authorities_raises_naming_the_sheet(tmp_path, monkeypatch):
    monkeypatch.setattr(aff, "MIN_AUTHORITIES", 300)
    with pytest.raises(ValueError, match=r"5a: only 4 local authority rows, expected at least 300"):
        aff.convert(FIXTURE, tmp_path / "o.csv")


@pytest.mark.parametrize("bad", ["nan", "inf", "1e5"])
def test_nan_inf_and_exponent_values_raise_naming_the_cell(tmp_path, bad):
    file = _altered(tmp_path, "5a", "E3", bad)
    with pytest.raises(ValueError, match=rf"5a E3: '{bad}' is not a plain number"):
        aff.convert(file, tmp_path / "o.csv")
