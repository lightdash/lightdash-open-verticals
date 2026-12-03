import csv
import json
from datetime import date
from pathlib import Path

import pytest

from loaders import sheets
from loaders.sources import govuk, house_building as hb
from tests.loaders import ods
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLES = FIXTURES / "housing_supply"
T253 = SAMPLES / "table_253_sample.ods"
T253A = SAMPLES / "table_253a_sample.ods"
TODAY = date(2026, 11, 26)


@pytest.fixture(autouse=True)
def small_fixture(monkeypatch):
    """The fixtures hold a handful of authorities a period, not the 290 the real guard demands."""
    monkeypatch.setattr(hb, "MIN_PERIOD_VALUES", 2)


def _rows(kind, sheet, mutate=None):
    path = T253 if kind == "annual" else T253A
    rows = [list(r) for r in sheets.read_sheet(path, sheet)]
    if mutate:
        mutate(rows)
    return rows


def _read(kind, sheet, mutate=None):
    return hb.read_sheet(_rows(kind, sheet, mutate), sheet, kind)


def _convert(tmp_path, *, today=TODAY, f253=T253, f253a=T253A):
    out = hb.convert(f253, f253a, tmp_path / "hb.csv", today=today)
    with out.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def _rewrite(tmp_path, source, mutate, name="edited.ods"):
    book = ods.read_all(source)
    mutate(book)
    return ods.write(tmp_path / name, book)


# --- the layout ---------------------------------------------------------------------------

def test_raw_columns_are_the_agreed_ones():
    assert hb.HEADER == ["area_code", "publisher_code", "area_name", "area_level", "period", "period_type", "tenure", "stage", "value"]
    assert dict(hb.SCHEMA)["value"] == "INT64"


def test_annual_sheet_names_are_financial_years():
    assert hb.parse_sheet_name("FY_2025_26", "annual") == ("2025-26", "financial_year", 2025)
    assert hb.parse_sheet_name("FY_1999_00", "annual") == ("1999-00", "financial_year", 1999)
    assert hb.parse_sheet_name("2025-26", "annual") == ("2025-26", "financial_year", 2025)


def test_quarterly_sheet_names_are_calendar_quarters():
    assert hb.parse_sheet_name("Q2_2026", "quarterly") == ("2026-Q2", "quarter", 2026 * 4 + 1)
    assert hb.parse_sheet_name("2026 Q2", "quarterly") == ("2026-Q2", "quarter", 2026 * 4 + 1)
    assert hb.parse_sheet_name("Q1_2005", "quarterly")[0] == "2005-Q1"


@pytest.mark.parametrize("name", ["Cover", "Contents", "Notes", "notes"])
def test_front_sheets_are_skipped(name):
    assert hb.parse_sheet_name(name, "annual") is None
    assert hb.parse_sheet_name(name, "quarterly") is None


@pytest.mark.parametrize("kind,name", [("annual", "FY_2025_27"), ("annual", "FY_2025"), ("annual", "Sheet4"),
                                       ("annual", "Q2_2026"), ("quarterly", "Q5_2026"), ("quarterly", "Q0_2026"),
                                       ("quarterly", "FY_2025_26"), ("quarterly", "Q2_26"), ("quarterly", "Summary")])
def test_a_data_looking_sheet_name_that_does_not_parse_raises(kind, name):
    with pytest.raises(ValueError, match=name):
        hb.parse_sheet_name(name, kind)


# --- reading one sheet --------------------------------------------------------------------

def test_one_annual_sheet_is_unpivoted_into_tenure_and_stage():
    rows = _read("annual", "FY_2025_26")
    wych = {(r[6], r[7]): r[8] for r in rows if r[2] == "Wychavon"}
    assert set(wych) == {(t, s) for t in ("private_enterprise", "housing_associations", "local_authority", "all")
                         for s in ("starts", "completions")}
    assert {r[4] for r in rows} == {"2025-26"} and {r[5] for r in rows} == {"financial_year"}
    england = {(r[6], r[7]): r[8] for r in rows if r[2] == "England"}
    assert england[("private_enterprise", "starts")] == "96330"
    assert england[("all", "completions")] == "143250"
    assert england[("local_authority", "starts")] == "1080"


def test_one_quarterly_sheet_has_the_period_type_quarter():
    rows = _read("quarterly", "Q2_2026")
    assert {r[4] for r in rows} == {"2026-Q2"} and {r[5] for r in rows} == {"quarter"}
    england = {(r[6], r[7]): r[8] for r in rows if r[2] == "England"}
    assert england[("all", "starts")] == "38510" and england[("housing_associations", "completions")] == "9880"


def test_levels_follow_the_code_and_the_group_names():
    levels = {(r[0], r[2]): r[3] for r in _read("quarterly", "Q2_2026")}
    assert levels[("E92000001", "England")] == "england"
    assert levels[("", "Unitary Authorities")] == "other"
    assert levels[("E11000001", "Greater Manchester (Met County)")] == "county"
    assert levels[("E10000016", "Kent")] == "county"
    assert levels[("E07000238", "Wychavon")] == "local_authority"


def test_england_on_the_annual_table_has_no_code_and_is_found_by_level():
    england = {(r[0], r[3]) for r in _read("annual", "FY_2025_26") if r[2] == "England"}
    assert england == {("", "england")}


def test_abolished_councils_keep_their_name_and_an_empty_code():
    rows = _read("annual", "FY_1980_81")
    york = {(r[0], r[3]) for r in rows if r[2] == "York"}
    assert york == {("", "local_authority")}
    assert {(r[0], r[3]) for r in rows if r[2] == "Greater London Council"} == {("", "other")}


def test_the_nameless_total_line_in_the_early_quarters_is_kept_and_labelled_other():
    rows = _read("quarterly", "Q1_2005")
    nameless = [r for r in rows if r[2] == ""]
    assert len(nameless) == 8 and {(r[0], r[3]) for r in nameless} == {("", "other")}
    assert {(r[6], r[7]): r[8] for r in nameless}[("all", "starts")] == "40190"


def test_a_nameless_row_that_carries_a_code_raises():
    def spoil(rows):
        rows[-1][0] = "Z9999"
    with pytest.raises(ValueError, match=r"Q1_2005.*no name.*Z9999"):
        _read("quarterly", "Q1_2005", spoil)


def test_a_published_value_is_a_whole_number_as_text():
    assert all(r[8].isdigit() for r in _read("quarterly", "Q2_2026"))


def test_the_same_council_twice_with_different_published_codes_loads():
    # Real file: two rows named Sedgemoor with ONS code E07000188 in every period to 2010 (DCLG codes N3210 and V3310)
    rows = _read("quarterly", "Q1_2005")
    sedgemoor = [r for r in rows if r[2] == "Sedgemoor" and (r[6], r[7]) == ("all", "starts")]
    assert [r[8] for r in sedgemoor] == ["60", "110"]


def test_the_same_published_code_twice_raises_naming_the_first_repeat():
    def spoil(rows):
        rows.append(list(rows[-2]))
    with pytest.raises(ValueError, match=r"repeated key.*R1845.*Wyre Forest.*2005-Q1"):
        _read("quarterly", "Q1_2005", spoil)


# --- layout guards ------------------------------------------------------------------------

@pytest.mark.parametrize("kind,sheet,header_row", [("annual", "FY_2025_26", 3), ("quarterly", "Q2_2026", 4)])
@pytest.mark.parametrize("col", [0, 1, 2, 3, 4, 7, 8, 11])
def test_a_moved_header_cell_raises_naming_the_sheet_and_cell(kind, sheet, header_row, col):
    def spoil(rows):
        rows[header_row][col] = "Something else"
    with pytest.raises(ValueError, match=rf"{sheet}: expected .* at {sheets.cell_ref(header_row, col)}"):
        _read(kind, sheet, spoil)


def test_the_annual_header_one_row_down_raises():
    def spoil(rows):
        rows.insert(3, [""] * 12)
    with pytest.raises(ValueError, match=r"FY_2025_26: expected 'DCLG code' at A4"):
        _read("annual", "FY_2025_26", spoil)


def test_the_quarterly_notes_column_is_checked():
    def spoil(rows):
        rows[4][12] = "Comments"
    with pytest.raises(ValueError, match=r"Q2_2026: expected 'Notes' at M5"):
        _read("quarterly", "Q2_2026", spoil)


def test_a_value_beyond_the_header_raises_naming_the_row():
    def spoil(rows):
        rows[5].extend(["", "7"])
    with pytest.raises(ValueError, match=r"Q2_2026 row 6.*beyond the header"):
        _read("quarterly", "Q2_2026", spoil)


def test_a_note_marker_in_the_notes_column_is_not_a_value():
    def spoil(rows):
        rows[6][12] = "[note 29] [note 36]"
    assert _read("quarterly", "Q2_2026", spoil) == _read("quarterly", "Q2_2026")


@pytest.mark.parametrize("bad", ["1e3", "nan", "n/a", "12.5"])
def test_a_value_that_is_not_a_whole_number_raises(bad):
    def spoil(rows):
        rows[6][5] = bad
    with pytest.raises(ValueError, match=r"Q2_2026 F7.*not a whole number"):
        _read("quarterly", "Q2_2026", spoil)


@pytest.mark.parametrize("bad", ["", "[x]", "[c]", ".."])
def test_an_empty_or_suppressed_value_raises_because_the_real_files_have_none(bad):
    def spoil(rows):
        rows[6][5] = bad
    with pytest.raises(ValueError, match=r"Q2_2026 F7: empty value"):
        _read("quarterly", "Q2_2026", spoil)


def test_one_blank_tenure_and_stage_column_raises_naming_the_cell():
    def spoil(rows):
        for row in rows[5:]:
            row[9] = ""
    with pytest.raises(ValueError, match=r"Q2_2026 J6: empty value"):
        _read("quarterly", "Q2_2026", spoil)


def test_the_title_must_carry_the_period_of_the_sheet_name():
    def annual(rows):
        rows[0][0] = "House building: permanent dwellings started and completed, by tenure and district, 2024-25"
    with pytest.raises(ValueError, match=r"FY_2025_26: expected text .*2025-26.* at A1"):
        _read("annual", "FY_2025_26", annual)

    def quarterly(rows):
        rows[0][0] = "House building: permanent dwellings started and completed, by tenure and district, January to March 2026"
    with pytest.raises(ValueError, match=r"Q2_2026: expected text .*April to June 2026.* at A1"):
        _read("quarterly", "Q2_2026", quarterly)


def test_a_title_for_another_table_raises():
    def spoil(rows):
        rows[0][0] = "Dwellings completed by size"
    with pytest.raises(ValueError, match=r"Q2_2026: expected text .* at A1"):
        _read("quarterly", "Q2_2026", spoil)


def test_a_sheet_with_no_data_rows_raises():
    with pytest.raises(ValueError, match="no data rows"):
        _read("quarterly", "Q2_2026", lambda rows: [rows.pop() for _ in range(len(rows) - 5)])


def test_too_few_local_authorities_with_a_value_in_a_period_raises(monkeypatch):
    monkeypatch.setattr(hb, "MIN_PERIOD_VALUES", 7)
    with pytest.raises(ValueError, match=r"Q2_2026: only 6 local authority value rows, expected at least 7"):
        _read("quarterly", "Q2_2026")


def test_a_period_below_the_real_floor_raises(monkeypatch):
    monkeypatch.undo()
    # the fixture sheet has 6 local authorities with a value; the real files give at least 296 in every period
    with pytest.raises(ValueError, match=r"Q2_2026: only 6 local authority value rows, expected at least 290"):
        _read("quarterly", "Q2_2026")


# --- periods, covers and the calendar -----------------------------------------------------

def test_every_sheet_of_both_workbooks_is_stacked(tmp_path):
    rows = _convert(tmp_path)
    assert rows[0] == hb.HEADER
    annual = {r[4] for r in rows[1:] if r[5] == "financial_year"}
    quarterly = {r[4] for r in rows[1:] if r[5] == "quarter"}
    assert min(annual) == "1980-81" and max(annual) == "2025-26" and len(annual) == 46
    assert min(quarterly) == "2005-Q1" and max(quarterly) == "2026-Q2" and len(quarterly) == 86


def test_a_missing_year_raises_naming_the_gap(tmp_path):
    book = _rewrite(tmp_path, T253, lambda b: b.pop("FY_2001_02"))
    with pytest.raises(ValueError, match=r"gap in the financial years between 2000-01 and 2002-03"):
        _convert(tmp_path, f253=book)


def test_a_missing_quarter_raises_naming_the_gap(tmp_path):
    book = _rewrite(tmp_path, T253A, lambda b: b.pop("Q3_2015"))
    with pytest.raises(ValueError, match=r"gap in the quarters between 2015-Q2 and 2015-Q4"):
        _convert(tmp_path, f253a=book)


def test_a_series_that_starts_late_raises(tmp_path):
    book = _rewrite(tmp_path, T253A, lambda b: b.pop("Q1_2005"))
    with pytest.raises(ValueError, match=r"should start at 2005-Q1 but starts at 2005-Q2"):
        _convert(tmp_path, f253a=book)


def test_a_sheet_that_is_not_a_period_raises(tmp_path):
    def rename(book):
        book["Q3_2015 copy"] = book.pop("Q3_2015")
    book = _rewrite(tmp_path, T253A, rename)
    with pytest.raises(ValueError, match="Q3_2015 copy"):
        _convert(tmp_path, f253a=book)


def test_the_cover_span_must_end_at_the_newest_sheet(tmp_path):
    def spoil(book):
        book["Cover"][0][0] = "Table 253a: Housing supply: indicators of new supply, England, 2005 Q1 to Q3 2026"
    with pytest.raises(ValueError, match=r"Cover.*Q3 2026.*2026-Q2"):
        _convert(tmp_path, f253a=_rewrite(tmp_path, T253A, spoil))

    def annual(book):
        book["Cover"][0][0] = "Table 253: Housing supply - indicators of new supply, England, 1980-81 to 2026-27"
    with pytest.raises(ValueError, match=r"Cover.*2026-27.*2025-26"):
        _convert(tmp_path, f253=_rewrite(tmp_path, T253, annual, "a.ods"))


def test_the_covers_must_name_their_own_table(tmp_path):
    def spoil(book):
        book["Cover"][0][0] = "Table 254: permanent dwellings completed, 2005 Q1 to Q2 2026"
    with pytest.raises(ValueError, match=r"Cover: expected text starting 'Table 253a:'"):
        _convert(tmp_path, f253a=_rewrite(tmp_path, T253A, spoil))
    with pytest.raises(ValueError, match=r"Cover: expected text starting 'Table 253:'"):
        _convert(tmp_path, f253=_rewrite(tmp_path, T253A, lambda b: None, "x.ods"))


def test_the_annual_workbook_must_come_from_the_same_edition_as_the_quarterly_one(tmp_path):
    def stale(book):
        for name, rows in book.items():
            if name.startswith("FY_"):
                rows[2][0] = "Source: Housing supply: indicators of new supply, 2026 Q1"
    with pytest.raises(ValueError, match=r"2026 Q1.*2026 Q2|2026-Q1.*2026-Q2"):
        _convert(tmp_path, f253=_rewrite(tmp_path, T253, stale))


def test_the_newest_quarter_must_be_the_latest_one_the_ministry_has_published():
    # Quarter ends plus 135 days: Q3 data (to 30 September) is due by 12 February, Q4 by 15 May, Q1 by 13 August,
    # Q2 by 12 November. The real publishing dates run from day 78 to day 121 after the quarter ends.
    q2_2026 = 2026 * 4 + 1
    hb.check_current("quarterly", q2_2026, date(2026, 11, 26))
    hb.check_current("quarterly", q2_2026, date(2027, 2, 11))
    hb.check_current("quarterly", q2_2026, date(2027, 2, 12))
    with pytest.raises(ValueError, match=r"2026-Q2.*2027-02-13.*2026-Q3.*late"):
        hb.check_current("quarterly", q2_2026, date(2027, 2, 13))
    with pytest.raises(ValueError, match=r"2026-Q1.*2026-11-13.*2026-Q2"):
        hb.check_current("quarterly", 2026 * 4, date(2026, 11, 13))


def test_the_newest_financial_year_must_be_the_latest_one_the_ministry_has_published():
    hb.check_current("annual", 2025, date(2026, 11, 26))
    hb.check_current("annual", 2025, date(2027, 8, 13))
    with pytest.raises(ValueError, match=r"2025-26.*2027-08-14.*2026-27.*late"):
        hb.check_current("annual", 2025, date(2027, 8, 14))


# --- finding the files and loading --------------------------------------------------------

@pytest.fixture
def api(monkeypatch):
    def fake(url, **kwargs):
        assert url.endswith(hb.LANDING)
        return json.loads((SAMPLES / "house_building_page.json").read_text())

    monkeypatch.setattr(govuk.http, "get_json", fake)


def test_files_are_found_by_title_prefix_and_the_edition_is_the_update_date(api):
    items = govuk.attachments(hb.LANDING)
    assert govuk.find_attachment(items, title_startswith=hb.TITLE_253).filename == "LiveTable253.ods"
    assert govuk.find_attachment(items, title_startswith=hb.TITLE_253A).filename == "LiveTable253a.ods"
    assert hb.edition() == "2026-09-24"


def _serve(monkeypatch, f253=T253, f253a=T253A):
    def download(url, target, **kw):
        target.write_bytes((f253a if target.name == "253a.ods" else f253).read_bytes())
        return target

    monkeypatch.setattr(hb.http, "download", download)


def test_load_replaces_the_one_table(api, monkeypatch, tmp_path):
    monkeypatch.setattr(hb, "_today", lambda: TODAY)
    _serve(monkeypatch)
    wh = FakeWarehouse()
    counts = hb.load(wh, tmp_path / "work")
    assert set(counts) == {"house_building"}
    assert len(wh.tables["house_building"]) == counts["house_building"] > 0


def test_nothing_is_replaced_when_the_second_workbook_is_bad(api, monkeypatch, tmp_path):
    monkeypatch.setattr(hb, "_today", lambda: TODAY)
    bad = tmp_path / "bad.ods"
    bad.write_bytes(b"not a workbook")
    _serve(monkeypatch, f253a=bad)
    wh = FakeWarehouse()
    wh.tables["house_building"] = [["old"]]
    with pytest.raises(Exception):
        hb.load(wh, tmp_path / "work")
    assert wh.tables == {"house_building": [["old"]]}


# --- fix round 1 ----------------------------------------------------------------------------

def test_the_publisher_code_is_loaded_beside_the_area_code():
    rows = _read("quarterly", "Q1_2005")
    sedgemoor = [r for r in rows if r[2] == "Sedgemoor" and (r[6], r[7]) == ("all", "starts")]
    assert [(r[0], r[1]) for r in sedgemoor] == [("E07000188", "N3210"), ("E07000188", "V3310")]
    assert {r[1] for r in rows if r[2] == "England"} == {"0000"}
    assert {r[1] for r in _read("annual", "FY_2025_26") if r[2] == "England"} == {""}
    assert {r[1] for r in _read("annual", "FY_1980_81") if r[2] == "York"} == {"F2740"}


def test_the_same_publisher_code_and_name_twice_in_a_period_raises():
    def spoil(rows):
        rows.append(list(rows[-2]))
    with pytest.raises(ValueError, match=r"repeated key.*R1845.*E07000239.*Wyre Forest.*2005-Q1"):
        _read("quarterly", "Q1_2005", spoil)


def test_a_known_repeat_is_allowed_inside_its_range_and_only_there():
    assert {r[1] for r in _read("quarterly", "Q1_2005") if r[2] == "South Somerset"} == {"X3215", "R3325"}

    def outside(rows):
        wych = next(r for r in rows if r[3] == "Wychavon")
        twin = list(wych)
        twin[0] = "X9999"
        rows.append(twin)
    with pytest.raises(ValueError, match=r"Q2_2026.*'Wychavon'.*H1840.*X9999.*not a known repeat"):
        _read("quarterly", "Q2_2026", outside)


def test_a_known_repeat_outside_its_period_range_raises():
    def spoil(rows):
        rows.append(["N3210", "39UC", "E07000188", "Sedgemoor"] + ["10"] * 8 + [""])
        rows.append(["V3310", "40UC", "E07000188", "Sedgemoor"] + ["10"] * 8 + [""])
    with pytest.raises(ValueError, match=r"Q2_2026.*E07000188.*N3210.*V3310.*not a known repeat"):
        _read("quarterly", "Q2_2026", spoil)


def test_one_code_under_two_publisher_codes_with_different_names_raises():
    def spoil(rows):
        twin = list(next(r for r in rows if r[3] == "Wychavon"))
        twin[0], twin[3] = "X9999", "Somewhere else"
        rows.append(twin)
    with pytest.raises(ValueError, match=r"Q2_2026.*E07000238.*H1840.*X9999.*not a known repeat"):
        _read("quarterly", "Q2_2026", spoil)


def test_the_known_repeats_are_the_ones_found_in_the_real_files():
    names = {(r.field, r.value, r.kind) for r in hb.KNOWN_REPEATS}
    assert {("code", "E07000188", "annual"), ("code", "E07000189", "annual"), ("code", "E07000191", "annual"),
            ("code", "E07000188", "quarterly"), ("code", "E07000189", "quarterly"), ("code", "E07000191", "quarterly"),
            ("name", "Milton Keynes", "annual"), ("name", "Peterborough", "annual"), ("name", "Warrington", "annual"),
            ("name", "Sedgemoor", "annual"), ("name", "South Somerset", "quarterly")} <= names


def test_milton_keynes_twice_is_allowed_in_the_early_annual_sheets():
    rows = _read("annual", "FY_1980_81")
    assert {r[1] for r in rows if r[2] == "Milton Keynes"} == {"A0475", "B0420"}


def test_a_code_less_name_that_is_not_in_the_table_raises():
    def spoil(rows):
        next(r for r in rows if r[3] == "York")[3] = "Atlantis"
    with pytest.raises(ValueError, match=r"'Atlantis'"):
        _read("annual", "FY_1980_81", spoil)


def test_two_sheets_for_the_same_period_raise(tmp_path):
    def spoil(book):
        book["2015-16"] = book["FY_2015_16"]
    book = _rewrite(tmp_path, T253, spoil)
    with pytest.raises(ValueError, match=r"'FY_2015_16' and '2015-16' are both 2015-16"):
        _convert(tmp_path, f253=book)


def test_convert_rejects_a_stale_quarterly_workbook(tmp_path):
    with pytest.raises(ValueError, match=r"2026-Q2.*2027-02-13.*2026-Q3.*late"):
        _convert(tmp_path, today=date(2027, 2, 13))
