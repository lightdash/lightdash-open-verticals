import csv
import json
from datetime import date
from pathlib import Path

import pytest

from loaders import sheets
from loaders.sources import govuk, net_additional_dwellings as nad
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLES = FIXTURES / "housing_supply"
T122 = SAMPLES / "table_122_sample.ods"
T123 = SAMPLES / "table_123_sample.ods"
TODAY = date(2026, 11, 26)


@pytest.fixture(autouse=True)
def small_fixture(monkeypatch):
    """The fixtures hold a handful of authorities a year, not the 290 the real guard demands."""
    monkeypatch.setattr(nad, "MIN_YEAR_VALUES", 2)


def _rows122(mutate=None):
    rows = [list(r) for r in sheets.read_sheet(T122, "LT_122")]
    if mutate:
        mutate(rows)
    return rows


def _read122(mutate=None):
    return nad.read_122(_rows122(mutate))


def _rows123(sheet, mutate=None):
    rows = [list(r) for r in sheets.read_sheet(T123, sheet)]
    if mutate:
        mutate(rows)
    return rows


def _read123(sheet, mutate=None):
    return nad.read_123_sheet(_rows123(sheet, mutate), sheet)


def _convert(tmp_path, *, today=TODAY, f122=T122, f123=T123):
    a, b = nad.convert(f122, f123, tmp_path / "a.csv", tmp_path / "b.csv", today=today)
    out = []
    for path in (a, b):
        with path.open(newline="", encoding="utf-8") as handle:
            out.append(list(csv.reader(handle)))
    return out


# --- the layout ---------------------------------------------------------------------------

def test_raw_columns_are_the_agreed_ones():
    assert nad.HEADER_122 == ["area_code", "publisher_code", "area_name", "area_level", "financial_year", "value"]
    assert nad.HEADER_123 == ["area_code", "publisher_code", "area_name", "area_level", "financial_year", "component", "value"]
    assert dict(nad.SCHEMA_122)["value"] == "FLOAT64" and dict(nad.SCHEMA_123)["value"] == "FLOAT64"


def test_sheet_names_are_years_or_skipped():
    assert nad.sheet_year("2025-26") == 2025
    assert nad.sheet_year("Cover") is None and nad.sheet_year("Contents") is None and nad.sheet_year("Notes") is None
    with pytest.raises(ValueError, match="2025-27"):
        nad.sheet_year("2025-27")
    with pytest.raises(ValueError, match="Draft"):
        nad.sheet_year("Draft")


# --- table 122 ------------------------------------------------------------------------------

def test_table_122_is_unpivoted_with_note_markers_stripped_from_the_year_headers():
    rows = _read122()
    assert {r[4] for r in rows} == {f"{y}-{str(y + 1)[2:]}" for y in range(2001, 2026)}
    assert len(rows) == 15 * 25
    assert nad.HEADER_122 and all(len(r) == 6 for r in rows)


def test_table_122_values_are_as_published_and_unavailable_cells_are_empty():
    rows = _read122()

    def value(code, year, name=None):
        return next(r[5] for r in rows if r[0] == code and r[4] == year and (name is None or r[2] == name))

    assert value("E06000022", "2001-02") == "270.399999999994"  # not a whole number: the Census 2021 adjustment
    assert value("E07000238", "2001-02") == "555"
    assert value("E06000060", "2001-02") == ""  # Buckinghamshire unitary did not exist: [x]
    assert value("E92000001", "2025-26") == "203688"
    assert not any(r[5] in ("[x]", "[z]") for r in rows)


def test_table_122_area_levels_come_from_the_geography_type_and_code():
    levels = {(r[0], r[2]): r[3] for r in _read122()}
    assert levels[("E92000001", "England")] == "england"
    assert levels[("", "Unitary Authorities")] == "other"
    assert levels[("", "London Boroughs")] == "other"
    assert levels[("", "Non-metropolitan Districts")] == "other"
    assert levels[("E10000016", "Kent")] == "county"
    assert levels[("E06000022", "Bath and North East Somerset")] == "local_authority"
    assert levels[("E07000004", "Aylesbury Vale")] == "local_authority"  # abolished in 2020 but still a row, with its code


def test_table_122_geography_type_that_disagrees_with_the_code_raises():
    def spoil(rows):
        next(r for r in rows if r[4] == "Kent")[0] = "Unitary authority"
    with pytest.raises(ValueError, match=r"LT_122.*'Kent'.*Unitary authority.*county"):
        _read122(spoil)


def test_table_122_unknown_geography_type_raises():
    def spoil(rows):
        next(r for r in rows if r[4] == "Kent")[0] = "Parish"
    with pytest.raises(ValueError, match=r"LT_122.*'Parish'"):
        _read122(spoil)


@pytest.mark.parametrize("cell", [(4, 0), (4, 1), (4, 2), (4, 3), (4, 4)])
def test_table_122_a_moved_header_cell_raises_naming_the_sheet_and_cell(cell):
    def spoil(rows):
        rows[cell[0]][cell[1]] = "Something else"
    with pytest.raises(ValueError, match=rf"LT_122: expected .* at {sheets.cell_ref(*cell)}"):
        _read122(spoil)


def test_table_122_header_on_another_row_raises():
    def spoil(rows):
        rows.insert(0, [""] * 30)
    with pytest.raises(ValueError, match=r"LT_122: expected text starting .*A1"):
        _read122(spoil)


def test_table_122_a_new_column_after_the_years_raises():
    def spoil(rows):
        rows[4][-1] = "Average"
    with pytest.raises(ValueError, match=r"'Average'"):
        _read122(spoil)


def test_table_122_a_value_beyond_the_header_raises_naming_the_row():
    def spoil(rows):
        rows[6].extend(["", "7"])
    with pytest.raises(ValueError, match=r"LT_122 row 7.*no heading"):
        _read122(spoil)


@pytest.mark.parametrize("bad", ["1e3", "nan", "n/a"])
def test_table_122_a_value_that_is_not_a_plain_number_raises(bad):
    def spoil(rows):
        rows[7][6] = bad
    with pytest.raises(ValueError, match=r"LT_122 G8.*not a plain number"):
        _read122(spoil)


def test_table_122_a_row_with_no_name_raises():
    def spoil(rows):
        rows[7][4] = ""
    with pytest.raises(ValueError, match=r"LT_122.*no authority name"):
        _read122(spoil)


def test_table_122_a_repeated_authority_raises_naming_it():
    rows = _read122()
    with pytest.raises(ValueError, match=r"repeated key.*E92000001.*England.*2001-02"):
        nad.check_rows_122(rows + [rows[0]])


def test_table_122_a_blank_year_column_raises_naming_the_year():
    def spoil(rows):
        for row in rows[5:]:
            row[-1] = ""
    with pytest.raises(ValueError, match=r"LT_122 2025-26: only 0 local authority value rows, expected at least 2"):
        _read122(spoil)


def test_table_122_years_must_run_without_a_gap():
    def spoil(rows):
        for row in rows:
            del row[10]
    with pytest.raises(ValueError, match=r"gap in the years between 2005-06 and 2007-08"):
        nad.check_years(nad.read_122(_rows122(spoil)), first=2001, where="LT_122")


def test_the_title_must_give_the_span_of_the_header():
    def spoil(rows):
        rows[0][0] = "Net additional dwellings by local authority district, England 2001-02 to 2024-25"
    with pytest.raises(ValueError, match=r"LT_122.*2024-25.*2025-26"):
        _read122(spoil)


# --- table 123 ------------------------------------------------------------------------------

def test_table_123_header_is_found_on_row_3_in_early_years_and_row_4_in_later_ones():
    early = [list(r) for r in sheets.read_sheet(T123, "2012-13")]
    late = [list(r) for r in sheets.read_sheet(T123, "2025-26")]
    assert nad.find_header(early, "2012-13") == 2
    assert nad.find_header(late, "2025-26") == 3
    assert len(early[2]) == 11 and len(late[3]) == 26


def test_table_123_header_not_in_the_first_six_rows_raises():
    def spoil(rows):
        rows[2:2] = [[""]] * 4
    with pytest.raises(ValueError, match=r"2012-13: no 'DCLG code' heading in the first 6 rows"):
        _read123("2012-13", spoil)


def test_table_123_early_and_late_layouts_both_read_by_heading():
    early = {(r[0], r[5]): r[6] for r in _read123("2012-13")}
    late = {(r[0], r[5]): r[6] for r in _read123("2025-26")}
    assert early[("E92000001", "new_build_completions")] == "118536"
    assert early[("E92000001", "adjustment_to_census_2021")] == "5889.10963238436"
    assert early[("E92000001", "net_additions")] == "130611.1096323843"
    assert {c for (code, c) in early} == {"new_build_completions", "net_conversions", "net_change_of_use",
                                           "net_other_gains_and_losses", "demolitions", "adjustment_to_census_2021",
                                           "net_additions"}
    assert late[("E92000001", "new_build_completions")] == "186638"
    assert late[("E92000001", "net_additions")] == "203688"
    assert late[("E92000001", "pdr_office_to_residential")] == "4005"
    assert late[("E92000001", "demolitions_pdr")] == "299"
    assert ("E92000001", "adjustment_to_census_2021") not in late  # absent from 2021-22 on, so no row


def test_table_123_a_heading_with_changed_case_and_spacing_gets_the_same_name():
    mid = {(r[0], r[5]) for r in _read123("2017-18")}
    assert ("E92000001", "net_change_of_use") in mid and ("E92000001", "net_additions") in mid
    assert ("E92000001", "pdr_light_industrial_to_residential") in mid


def test_table_123_a_column_with_no_name_in_the_mapping_raises_naming_the_cell():
    def spoil(rows):
        rows[3][8] = "Net brand new column"
    with pytest.raises(ValueError, match=r"2025-26: no component name for the heading 'Net brand new column' at I4"):
        _read123("2025-26", spoil)


def test_table_123_a_new_column_in_a_later_year_is_kept_once_it_is_named(monkeypatch):
    monkeypatch.setitem(nad.MAIN_COMPONENTS, "net brand new column", "net_brand_new_column")

    def spoil(rows):
        rows[3].append("Net brand new column")
        for i, row in enumerate(rows[4:]):
            row.append(float(i))
    rows = _read123("2025-26", spoil)
    assert {r[5] for r in rows if r[0] == "E92000001"} >= {"net_brand_new_column", "net_additions"}


def test_table_123_the_same_component_twice_in_one_sheet_raises():
    def spoil(rows):
        rows[3][25] = "Net conversions"
    with pytest.raises(ValueError, match=r"2025-26: .*'net_conversions' twice"):
        _read123("2025-26", spoil)


@pytest.mark.parametrize("col,text", [(0, "DCLG codes"), (1, "Prior ONS code"), (2, "Current code"), (3, "Name")])
def test_table_123_an_identifier_heading_that_moved_raises_naming_the_cell(col, text):
    def spoil(rows):
        rows[3][col] = text
    cell = sheets.cell_ref(3, col)
    pattern = r"no 'DCLG code' heading" if col == 0 else rf"2025-26: expected .* at {cell}"
    with pytest.raises(ValueError, match=pattern):
        _read123("2025-26", spoil)


def test_table_123_a_value_below_a_blank_heading_raises():
    def spoil(rows):
        for row in rows:
            row.append("")
        rows[5][-1] = "12"
    with pytest.raises(ValueError, match=r"2025-26 row 6.*no heading"):
        _read123("2025-26", spoil)


def test_table_123_a_value_that_is_not_a_plain_number_raises():
    def spoil(rows):
        rows[5][6] = "n/a"
    with pytest.raises(ValueError, match=r"2025-26 G6.*not a plain number"):
        _read123("2025-26", spoil)


def test_table_123_the_title_must_name_the_table_and_the_year_of_the_sheet():
    def spoil(rows):
        rows[0][0] = "Housing supply; net additional dwellings, component flows of, by local authority district, England, 2024-25"
    with pytest.raises(ValueError, match=r"2025-26: .*title.*2024-25"):
        _read123("2025-26", spoil)

    def other_table(rows):
        rows[0][0] = "Table 124  Housing supply; communal accommodation, 2012-13"
    with pytest.raises(ValueError, match=r"2012-13: .*title"):
        _read123("2012-13", other_table)


def test_table_123_levels_follow_the_code_and_group_rows_are_other():
    levels = {(r[0], r[2]): r[3] for r in _read123("2025-26")}
    assert levels[("E92000001", "England")] == "england"
    assert levels[("", "Shire Districts")] == "other"
    assert levels[("E11000001", "Greater Manchester (Met County)")] == "county"
    assert levels[("E10000016", "Kent")] == "county"
    assert levels[("E07000238", "Wychavon")] == "local_authority"


def test_table_123_a_row_with_no_name_raises():
    def spoil(rows):
        rows[5][3] = ""
    with pytest.raises(ValueError, match=r"2025-26.*no authority name"):
        _read123("2025-26", spoil)


def test_table_123_too_few_authorities_with_a_value_raises():
    def spoil(rows):
        for row in rows[4:]:
            if str(row[2]).startswith("E07"):
                for i in range(4, len(row)):
                    row[i] = ""
    with pytest.raises(ValueError, match=r"2025-26 \w+: only 1 local authority value rows, expected at least 2"):
        _read123("2025-26", spoil)


def test_table_123_a_repeated_row_raises_naming_it():
    rows = _read123("2025-26")
    with pytest.raises(ValueError, match=r"repeated key.*E92000001.*England.*2025-26.*new_build_completions"):
        nad.check_rows_123(rows + [rows[0]])


# --- converting both -------------------------------------------------------------------------

def test_every_year_sheet_is_read_and_cover_contents_and_notes_are_skipped(tmp_path):
    _, components = _convert(tmp_path)
    assert {r[4] for r in components[1:]} == {f"{y}-{str(y + 1)[2:]}" for y in range(2012, 2026)}


def test_the_two_tables_load_the_same_figure_for_england_in_the_latest_year(tmp_path):
    net, components = _convert(tmp_path)
    assert net[0] == nad.HEADER_122 and components[0] == nad.HEADER_123
    latest = next(r[5] for r in net[1:] if r[2] == "England" and r[4] == "2025-26")
    assert latest == next(r[6] for r in components[1:] if r[2] == "England" and r[4] == "2025-26" and r[5] == "net_additions")


def test_a_gap_in_the_year_sheets_raises_naming_it(tmp_path):
    book = _drop_sheet(tmp_path, "2018-19")
    with pytest.raises(ValueError, match=r"gap in the years between 2017-18 and 2019-20"):
        _convert(tmp_path, f123=book)


def test_a_sheet_that_is_not_a_year_and_not_a_known_front_sheet_raises(tmp_path):
    book = _rename_sheet(tmp_path, "2018-19", "2018-19 draft")
    with pytest.raises(ValueError, match=r"2018-19 draft"):
        _convert(tmp_path, f123=book)


def test_the_two_tables_must_end_in_the_same_year(tmp_path):
    def shorten(book):
        book.pop("2025-26")
        book["Cover"][0][0] = book["Cover"][0][0].replace("to 2025-26", "to 2024-25")
    book = _rewrite(tmp_path, T123, shorten, "short.ods")
    with pytest.raises(ValueError, match=r"table 122 ends in 2025-26 but table 123 ends in 2024-25"):
        _convert(tmp_path, f123=book)


def test_a_table_123_cover_with_another_table_number_raises(tmp_path):
    book = _edit_cell(tmp_path, "Cover", 0, 0, "Net Additional Dwellings, Table 124: communal accommodation, 2012-13 to 2025-26")
    with pytest.raises(ValueError, match=r"Cover: expected text containing 'Table 123:'"):
        _convert(tmp_path, f123=book)


def test_the_cover_span_must_end_where_the_sheets_end(tmp_path):
    book = _edit_cell(tmp_path, "Cover", 0, 0, "Net Additional Dwellings, Table 123: net additional dwellings, component flows of, by local authority district, England, 2012-13 to 2026-27")
    with pytest.raises(ValueError, match=r"Cover.*2026-27.*2025-26"):
        _convert(tmp_path, f123=book)


def test_table_122_cover_with_another_table_number_raises(tmp_path):
    book = _edit_cell(tmp_path, "Cover", 0, 0, "Table 120: something else", source=T122, name="c122.ods")
    with pytest.raises(ValueError, match=r"Cover: expected text starting 'Table 122:'"):
        _convert(tmp_path, f122=book)


# --- the publishing calendar -------------------------------------------------------------------

def test_the_newest_year_must_be_the_latest_one_the_ministry_has_published():
    # Published in November (7 to 29 November in 2013 to 2026). 2025-26 came out on 26 November 2026.
    nad.check_current(2025, date(2026, 11, 26))
    nad.check_current(2024, date(2026, 11, 30))  # the window for 2025-26 has not closed
    nad.check_current(2025, date(2027, 11, 30))  # 2026-27 is not due until the window closes
    with pytest.raises(ValueError, match=r"2024-25.*2026-12-01.*2025-26"):
        nad.check_current(2024, date(2026, 12, 1))
    with pytest.raises(ValueError, match=r"late"):
        nad.check_current(2025, date(2027, 12, 1))


# --- finding the files and loading -------------------------------------------------------------

@pytest.fixture
def api(monkeypatch):
    def fake(url, **kwargs):
        assert url.endswith(nad.LANDING)
        return json.loads((SAMPLES / "net_supply_page.json").read_text())

    monkeypatch.setattr(govuk.http, "get_json", fake)


def test_files_are_found_by_title_prefix_and_the_edition_is_the_update_date(api):
    items = govuk.attachments(nad.LANDING)
    assert govuk.find_attachment(items, title_startswith=nad.TITLE_122).filename == "Live_Table_122.ods"
    assert govuk.find_attachment(items, title_startswith=nad.TITLE_123).filename == "Live_Table_123.ods"
    assert nad.edition() == "2026-11-26"


def _serve(monkeypatch, f122=T122, f123=T123):
    def download(url, target, **kw):
        target.write_bytes((f122 if "122" in target.name else f123).read_bytes())
        return target

    monkeypatch.setattr(nad.http, "download", download)


def test_load_replaces_both_tables(api, monkeypatch, tmp_path):
    monkeypatch.setattr(nad, "_today", lambda: TODAY)
    _serve(monkeypatch)
    wh = FakeWarehouse()
    counts = nad.load(wh, tmp_path / "work")
    assert set(counts) == {"net_additional_dwellings", "net_additional_dwellings_components"}
    assert counts["net_additional_dwellings"] == 15 * 25
    assert len(wh.tables["net_additional_dwellings_components"]) == counts["net_additional_dwellings_components"]


def test_nothing_is_replaced_when_the_second_workbook_is_bad(api, monkeypatch, tmp_path):
    monkeypatch.setattr(nad, "_today", lambda: TODAY)
    bad = tmp_path / "bad.ods"
    bad.write_bytes(b"not a workbook")
    _serve(monkeypatch, f123=bad)
    wh = FakeWarehouse()
    wh.tables["net_additional_dwellings"] = [["old"]]
    with pytest.raises(Exception):
        nad.load(wh, tmp_path / "work")
    assert wh.tables == {"net_additional_dwellings": [["old"]]}


# --- fix round 1 ----------------------------------------------------------------------------

def test_the_publisher_code_is_loaded_beside_the_area_code():
    rows122 = _read122()
    assert {r[1] for r in rows122 if r[2] == "Wychavon"} == {"H1840"}
    assert {r[1] for r in rows122 if r[2] == "England"} == {""}
    assert {r[1] for r in _read123("2025-26") if r[2] == "Wychavon"} == {"H1840"}


def test_the_same_publisher_code_twice_raises_naming_it():
    rows = _read123("2025-26")
    with pytest.raises(ValueError, match=r"repeated key.*E92000001.*England.*2025-26.*new_build_completions"):
        nad.check_rows_123(rows + [rows[0]])


@pytest.mark.parametrize("flow", ["new_build_completions", "net_conversions", "net_change_of_use",
                                  "net_other_gains_and_losses", "demolitions", "net_additions"])
def test_a_blank_main_flow_column_raises_naming_the_year_and_flow(flow):
    col = {"new_build_completions": 4, "net_conversions": 13, "net_change_of_use": 14,
           "net_other_gains_and_losses": 22, "demolitions": 23, "net_additions": 25}[flow]

    def spoil(rows):
        for row in rows[4:]:
            row[col] = ""
    with pytest.raises(ValueError, match=rf"2025-26 {flow}: only 0 local authority value rows, expected at least 2"):
        _read123("2025-26", spoil)


def test_a_year_below_the_real_floor_raises(monkeypatch):
    monkeypatch.undo()
    # the fixture has 3 local authorities a year; the real files give at least 296 for every flow
    with pytest.raises(ValueError, match=r"2025-26 \w+: only 3 local authority value rows, expected at least 290"):
        _read123("2025-26")
    with pytest.raises(ValueError, match=r"LT_122 2001-02: only \d+ local authority value rows, expected at least 290"):
        _read122()


def test_a_pdr_heading_is_mapped_inside_its_own_block_only():
    # "Of which under PDR: office to residential" belongs under net change of use; under new build it must not load
    def spoil(rows):
        rows[3][5] = "Of which under PDR: office to residential"
    with pytest.raises(ValueError, match=r"2025-26: no component name for the heading 'Of which under PDR: office to residential' "
                                          r"at F4 under 'new_build_completions'"):
        _read123("2025-26", spoil)

    def bare(rows):
        rows[3][15] = "Of which under PDR"
    with pytest.raises(ValueError, match=r"'Of which under PDR' at P4 under 'net_change_of_use'"):
        _read123("2025-26", bare)


def test_a_pdr_heading_before_any_main_flow_raises():
    def spoil(rows):
        rows[3][4] = "Of which under PDR: total to residential"
    with pytest.raises(ValueError, match=r"2025-26: no component name for the heading .* at E4"):
        _read123("2025-26", spoil)


def test_the_main_flows_add_up_to_net_additions_for_england(tmp_path):
    def spoil(book):
        book["2025-26"][4][4] += 5.0  # England's new build
    book = _rewrite(tmp_path, T123, spoil, "off.ods")
    with pytest.raises(ValueError, match=r"2025-26.*England.*203693.*203688"):
        _convert(tmp_path, f123=book)


def test_the_census_adjustment_is_part_of_the_sum_in_the_years_that_have_it(tmp_path):
    def spoil(book):
        book["2012-13"][2 + 1 + 0][9] += 3.0  # England's adjustment to Census 2021
    book = _rewrite(tmp_path, T123, spoil, "off.ods")
    with pytest.raises(ValueError, match=r"2012-13.*England"):
        _convert(tmp_path, f123=book)


def test_a_difference_of_less_than_one_dwelling_is_tolerated():
    rows = _read123("2025-26")
    for r in rows:
        if r[2] == "England" and r[5] == "net_additions":
            r[6] = "203688.5"
    nad.check_england_adds_up(rows)


def test_a_year_with_no_england_row_raises():
    rows = [r for r in _read123("2025-26") if r[2] != "England"]
    with pytest.raises(ValueError, match=r"2025-26: no England row"):
        nad.check_england_adds_up(rows)


def test_convert_rejects_a_stale_workbook(tmp_path):
    with pytest.raises(ValueError, match=r"2025-26.*2027-12-01.*late"):
        _convert(tmp_path, today=date(2027, 12, 1))


# --- helpers that rewrite a fixture workbook ------------------------------------------------------

def _rewrite(tmp_path, source, mutate, name):
    from tests.loaders import ods

    book = ods.read_all(source)
    mutate(book)
    target = tmp_path / name
    ods.write(target, book)
    return target


def _drop_sheet(tmp_path, sheet, name="gap.ods"):
    return _rewrite(tmp_path, T123, lambda book: book.pop(sheet), name)


def _rename_sheet(tmp_path, old, new):
    def mutate(book):
        book[new] = book.pop(old)
    return _rewrite(tmp_path, T123, mutate, "renamed.ods")


def _edit_cell(tmp_path, sheet, row, col, text, *, source=T123, name="edited.ods"):
    def mutate(book):
        book[sheet][row][col] = text
    return _rewrite(tmp_path, source, mutate, name)
