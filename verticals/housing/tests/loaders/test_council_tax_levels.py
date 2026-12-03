import csv
import json
from datetime import date
from pathlib import Path

import pytest

from loaders import sheets
from loaders.sources import council_tax_levels as lev, govuk
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLES = FIXTURES / "council_tax"
BAND_D = SAMPLES / "band_d_sample.ods"
PER_DWELLING = SAMPLES / "ct_per_dwelling_sample.ods"
TODAY = date(2026, 11, 26)
SPEC = {s.measure: s for s in lev.SHEETS}

# Rows held by each fixture sheet, and the years each sheet covers
ROWS = {"average_per_dwelling": 7, "band_d_including_parish": 13, "band_d_excluding_parish": 13, "band_d_area": 10}
YEARS = {"average_per_dwelling": 34, "band_d_including_parish": 34, "band_d_excluding_parish": 31, "band_d_area": 34}


@pytest.fixture(autouse=True)
def small_fixture(monkeypatch):
    """The fixtures hold three or four authorities per sheet, not the 300 the real guard demands."""
    monkeypatch.setattr(lev, "MIN_AUTHORITIES", 3)
    monkeypatch.setattr(lev, "MIN_YEAR_VALUES", 2, raising=False)


def _sheet_rows(measure, mutate=None):
    spec = SPEC[measure]
    rows = sheets.read_sheet(BAND_D if spec.workbook == "band_d" else PER_DWELLING, spec.sheet)
    rows = [list(r) for r in rows]
    if mutate:
        mutate(rows)
    return rows


def _read(measure, mutate=None):
    return lev.read_sheet(_sheet_rows(measure, mutate), SPEC[measure])


def _convert(tmp_path, *, today=TODAY, band_d=BAND_D, per_dwelling=PER_DWELLING, year="2026-27"):
    out = lev.convert(band_d, per_dwelling, tmp_path / "levels.csv", year=year, today=today)
    with out.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


# --- the layout ----------------------------------------------------------------------------

def test_raw_columns_are_the_agreed_six():
    assert lev.HEADER == ["area_code", "area_name", "area_level", "measure", "financial_year", "value"]
    assert dict(lev.SCHEMA)["value"] == "FLOAT64"
    assert [m for m in SPEC] == ["band_d_area", "band_d_including_parish", "band_d_excluding_parish", "average_per_dwelling"]


def test_financial_years_are_written_as_2026_27():
    assert lev.financial_year("1993 to 1994") == "1993-94"
    assert lev.financial_year("1999 to 2000") == "1999-00"
    assert lev.financial_year("2026 to 2027") == "2026-27"
    with pytest.raises(ValueError, match="2026 to 2028"):
        lev.financial_year("2026 to 2028")


def test_every_sheet_is_unpivoted_to_one_row_per_authority_and_year(tmp_path):
    rows = _convert(tmp_path)
    assert rows[0] == lev.HEADER
    for measure, authorities in ROWS.items():
        assert sum(1 for r in rows[1:] if r[3] == measure) == authorities * YEARS[measure]
    assert {r[4] for r in rows[1:] if r[3] == "band_d_excluding_parish"} == {f"{y}-{str(y + 1)[2:]}" for y in range(1996, 2027)}
    assert min(r[4] for r in rows[1:] if r[3] == "band_d_area") == "1993-94"


def test_the_ods_files_are_read_with_calamine_without_the_opendocument_crash():
    rows = sheets.read_sheet(BAND_D, "Area_CT")
    assert rows[2][2] == "Authority"


def test_a_value_is_the_published_number_and_suppressed_cells_are_empty(tmp_path):
    rows = _convert(tmp_path)

    def value(code, measure, year, name=None):
        return next(r[5] for r in rows[1:] if r[0] == code and r[3] == measure and r[4] == year and (name is None or r[1] == name))

    assert value("E07000223", "average_per_dwelling", "2026-27") == "2030.5"
    assert value("E07000223", "band_d_including_parish", "2026-27") == "376.01"
    assert value("E07000026", "average_per_dwelling", "2026-27") == ""  # Allerdale no longer exists: [z]
    assert value("E07000026", "average_per_dwelling", "1993-94") == "406"
    assert value("", "band_d_area", "2026-27", "England") == "2391.52"
    assert not any(r[5] in ("[z]", "[x]", "[r]") for r in rows[1:])
    assert all(r[5] == "" or r[5].replace(".", "", 1).isdigit() for r in rows[1:])


def test_a_note_marker_in_the_notes_column_is_not_a_value(tmp_path):
    rows = _convert(tmp_path)
    assert not any("Notes" in r[4] for r in rows[1:])
    assert {r[4][:2] for r in rows[1:]} <= {"19", "20"}


# --- codes and levels ----------------------------------------------------------------------

def test_abolished_authorities_keep_their_name_and_an_empty_code():
    york = [r for r in _read("average_per_dwelling") if r[1] == "York"]
    assert {r[0] for r in york} == {""} and len(york) == 34
    bath = [r for r in _read("band_d_area") if r[1] == "Bath"]
    assert {r[0] for r in bath} == {""} and {r[2] for r in bath} == {"local_authority"}


def test_england_keeps_the_code_each_sheet_gives_it():
    assert {(r[0], r[2]) for r in _read("average_per_dwelling") if r[1] == "England"} == {("TE", "england")}
    assert {(r[0], r[2]) for r in _read("band_d_area") if r[1] == "England"} == {("", "england")}


def test_area_level_follows_the_class_column():
    levels = {}
    for measure in ("band_d_including_parish", "average_per_dwelling"):
        for code, name, level, *_ in _read(measure):
            levels[name] = level
    assert levels["Adur"] == "local_authority" and levels["York UA"] == "local_authority"
    assert levels["Bedfordshire"] == "county" and levels["Cambridgeshire"] == "county"
    assert levels["Avon & Somerset Police Authority"] == "police"
    assert levels["Avon Combined Fire Authority"] == "fire"
    assert levels["Greater Manchester Fire & CD Authority"] == "fire"
    assert levels["Greater London Authority"] == "greater_london_authority"
    assert levels["Cambridgeshire and Peterborough Combined Authority"] == "combined_authority"


def test_summary_rows_on_the_area_sheet_are_marked_as_aggregates():
    levels = {r[1]: r[2] for r in _read("band_d_area")}
    assert levels["England"] == "england"
    assert levels["Inner London boroughs (excluding GLA)"] == "aggregate"
    assert levels["Combined Authorities"] == "aggregate"
    assert levels["England excluding parishes"] == "aggregate"
    assert levels["Metropolitan police authorities"] == "aggregate"
    assert levels["Greater London Authority"] == "greater_london_authority"
    assert levels["Adur"] == "local_authority"


def test_a_class_of_dash_gives_an_empty_level_instead_of_a_guess():
    medina = [r for r in _read("average_per_dwelling") if r[1] == "Medina"]
    assert {r[2] for r in medina} == {""}


def test_an_unknown_class_stops_the_load():
    def spoil(rows):
        rows[4][4] = "XX"
    with pytest.raises(ValueError, match=r"'XX'"):
        _read("band_d_including_parish", spoil)


def test_current_must_be_yes_or_no():
    def spoil(rows):
        rows[3][3] = "MAYBE"
    with pytest.raises(ValueError, match=r"'MAYBE'"):
        _read("average_per_dwelling", spoil)


# --- layout guards -------------------------------------------------------------------------

@pytest.mark.parametrize("measure,cell", [("band_d_area", (2, 5)), ("band_d_including_parish", (2, 2)), ("average_per_dwelling", (2, 1))])
def test_a_moved_header_cell_raises_naming_the_sheet_and_cell(measure, cell):
    def spoil(rows):
        rows[cell[0]][cell[1]] = "Something else"
    sheet = SPEC[measure].sheet
    with pytest.raises(ValueError, match=rf"{sheet}: expected .* at {sheets.cell_ref(*cell)}"):
        _read(measure, spoil)


def test_a_changed_title_raises_naming_the_sheet():
    def spoil(rows):
        rows[0][0] = "Table 9: something else"
    with pytest.raises(ValueError, match=r"inc_PP: expected text starting .*A1"):
        _read("band_d_including_parish", spoil)


def test_a_new_column_after_the_years_raises():
    def spoil(rows):
        rows[2][-1] = "Average"
    with pytest.raises(ValueError, match=r"Average_Per_Dwelling.*'Average'"):
        _read("average_per_dwelling", spoil)


def test_a_header_that_is_not_a_financial_year_raises():
    def spoil(rows):
        rows[2][-2] = "2026 to 2028"
    with pytest.raises(ValueError, match=r"2026 to 2028"):
        _read("average_per_dwelling", spoil)


def test_a_value_below_a_blank_header_raises_naming_the_cell():
    def spoil(rows):
        for row in rows:
            row.append("")
        rows[3][-1] = "12"
    with pytest.raises(ValueError, match=r"Average_Per_Dwelling.*row 4.*no header"):
        _read("average_per_dwelling", spoil)


def test_a_value_beyond_the_header_raises():
    def spoil(rows):
        rows[3].extend(["", "", "7"])
    with pytest.raises(ValueError, match=r"row 4"):
        _read("average_per_dwelling", spoil)


@pytest.mark.parametrize("bad", ["1e3", "nan", "n/a"])
def test_a_value_that_is_not_a_plain_number_raises(bad):
    def spoil(rows):
        rows[3][-2] = bad
    with pytest.raises(ValueError, match=r"Average_Per_Dwelling.*not a plain number"):
        _read("average_per_dwelling", spoil)


def test_a_row_with_no_authority_name_raises():
    def spoil(rows):
        rows[4][2] = ""
    with pytest.raises(ValueError, match=r"Average_Per_Dwelling.*no .*name"):
        _read("average_per_dwelling", spoil)


def test_a_sheet_with_no_data_rows_raises(tmp_path):
    def empty(rows):
        del rows[3:]
    with pytest.raises(ValueError, match="no data rows"):
        _read("average_per_dwelling", empty)


# --- years ---------------------------------------------------------------------------------

def test_a_missing_year_raises_naming_the_gap():
    def spoil(rows):
        for row in rows:
            del row[10]  # one year column goes
    rows = _sheet_rows("average_per_dwelling", spoil)
    with pytest.raises(ValueError, match=r"gap in the years between"):
        lev.check_years(lev.read_sheet(rows, SPEC["average_per_dwelling"]), SPEC["average_per_dwelling"], newest="2026-27")


def test_each_series_must_start_in_its_own_first_year():
    rows = _read("band_d_excluding_parish")
    assert min(r[4] for r in rows) == "1996-97"
    lev.check_years(rows, SPEC["band_d_excluding_parish"], newest="2026-27")
    with pytest.raises(ValueError, match=r"should start at 1993-94 but starts at 1996-97"):
        lev.check_years(rows, lev.SHEETS[0], newest="2026-27")


def test_the_newest_year_must_be_the_one_in_the_file_name():
    rows = _read("average_per_dwelling")
    with pytest.raises(ValueError, match=r"newest.*2026-27.*file.*2027-28"):
        lev.check_years(rows, SPEC["average_per_dwelling"], newest="2027-28")


def test_data_older_than_the_file_name_claims_raises(tmp_path):
    with pytest.raises(ValueError, match=r"2026-27"):
        _convert(tmp_path, year="2025-26")


def test_the_newest_year_must_be_the_current_financial_year_from_1_april():
    lev.check_current("2026-27", date(2026, 4, 1))
    lev.check_current("2026-27", date(2027, 3, 31))  # 2027-28 is published in March, so last year's is fine until 1 April
    lev.check_current("2026-27", date(2026, 11, 26))
    with pytest.raises(ValueError, match=r"2026-27.*2027-04-01.*2027-28"):
        lev.check_current("2026-27", date(2027, 4, 1))
    with pytest.raises(ValueError, match=r"2026-27.*2028-06-01"):
        lev.check_current("2026-27", date(2028, 6, 1))


def test_the_year_in_a_file_name_is_read():
    assert lev.year_from_name("Band_D_2026-27.ods") == "2026-27"
    with pytest.raises(LookupError, match="no financial year"):
        lev.year_from_name("Band_D.ods")


# --- duplicates and counts -----------------------------------------------------------------

def test_a_repeated_authority_raises_naming_it(tmp_path):
    rows = _read("band_d_including_parish")
    with pytest.raises(ValueError, match=r"repeated key.*E07000223.*Adur.*band_d_including_parish.*1993-94"):
        lev.check_rows(rows + [rows[0]], SPEC["band_d_including_parish"])


def test_the_real_minimum_is_three_hundred_authorities(monkeypatch):
    monkeypatch.undo()
    assert lev.MIN_AUTHORITIES == 300


def test_too_few_authorities_raises():
    def keep_two(rows):
        del rows[6:]
    with pytest.raises(ValueError, match=r"Average_Per_Dwelling.*only 2 .*at least 3"):
        _read("average_per_dwelling", keep_two)


# --- finding the files and loading ----------------------------------------------------------

@pytest.fixture
def api(monkeypatch):
    def fake(url, **kwargs):
        assert url.endswith(lev.LANDING)
        return json.loads((FIXTURES / "council_tax/levels_page.json").read_text())

    monkeypatch.setattr(govuk.http, "get_json", fake)


def test_files_are_found_by_title_prefix_and_the_edition_names_the_year(api):
    items = govuk.attachments(lev.LANDING)
    assert govuk.find_attachment(items, title_startswith=lev.BAND_D_TITLE).filename == "Band_D_2026-27.ods"
    assert govuk.find_attachment(items, title_startswith=lev.PER_DWELLING_TITLE).filename == "CT_per_dwelling_2026-27.ods"
    assert lev.edition() == "2026-27, 2026-05-13"


def test_the_two_files_must_name_the_same_year(api, monkeypatch, tmp_path):
    page = json.loads((FIXTURES / "council_tax/levels_page.json").read_text())
    for a in page["details"]["attachments"]:
        if a["title"].startswith("Average Council Tax"):
            a["filename"] = "CT_per_dwelling_2025-26.ods"
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: page)
    with pytest.raises(ValueError, match=r"2026-27.*2025-26"):
        lev.edition()


def _serve(monkeypatch, band_d=BAND_D, per_dwelling=PER_DWELLING):
    def download(url, target, **kw):
        target.write_bytes((band_d if target.name == "band_d.ods" else per_dwelling).read_bytes())
        return target

    monkeypatch.setattr(lev.http, "download", download)


def test_load_replaces_the_one_table(api, monkeypatch, tmp_path):
    monkeypatch.setattr(lev, "_today", lambda: TODAY)
    _serve(monkeypatch)
    wh = FakeWarehouse()
    total = sum(ROWS[m] * YEARS[m] for m in ROWS)
    assert lev.load(wh, tmp_path / "work") == {"council_tax_levels": total}
    assert len(wh.tables["council_tax_levels"]) == total


def test_nothing_is_replaced_when_the_second_workbook_is_bad(api, monkeypatch, tmp_path):
    monkeypatch.setattr(lev, "_today", lambda: TODAY)
    bad = tmp_path / "bad.ods"
    bad.write_bytes(b"not a workbook")
    _serve(monkeypatch, band_d=bad)
    wh = FakeWarehouse()
    wh.tables["council_tax_levels"] = [["old"]]
    with pytest.raises(Exception):
        lev.load(wh, tmp_path / "work")
    assert wh.tables == {"council_tax_levels": [["old"]]}


# --- fix round 1: a blank year, a blank Region ----------------------------------------------

def _blank_year_column(rows, label="2026 to 2027"):
    col = [str(c).strip() for c in rows[2]].index(label)
    for row in rows[3:]:
        row[col] = ""


@pytest.mark.parametrize("measure", list(ROWS))
def test_a_wholly_blank_newest_year_raises_naming_the_measure_and_year(measure):
    with pytest.raises(ValueError, match=rf"{measure} 2026-27: only 0 local authority value rows, expected at least 2"):
        _read(measure, _blank_year_column)


def test_an_early_year_that_is_blank_raises_too():
    with pytest.raises(ValueError, match=r"band_d_area 1993-94: only 0 local authority value rows"):
        _read("band_d_area", lambda rows: _blank_year_column(rows, "1993 to 1994"))


def test_the_per_year_floor_is_the_current_number_of_billing_authorities(monkeypatch):
    monkeypatch.undo()
    # every real year column has at least 296 local authority codes with a value; the floor sits just under
    assert lev.MIN_YEAR_VALUES == 290


def test_a_real_authority_row_with_no_region_raises_instead_of_becoming_an_aggregate():
    def spoil(rows):
        adur = next(r for r in rows[3:] if r[2] == "Adur")
        adur[5] = "[z]"
    with pytest.raises(ValueError, match=r"Area_CT.*'Adur'.*no Region.*local authority code"):
        _read("band_d_area", spoil)


def test_a_group_row_with_an_ons_authority_code_and_no_region_raises():
    def spoil(rows):
        group = next(r for r in rows[3:] if r[2] == "Combined Authorities")
        group[1] = "E06000014"
    with pytest.raises(ValueError, match=r"'Combined Authorities'.*E06000014"):
        _read("band_d_area", spoil)


def test_class_dash_is_accepted_only_for_medina_on_the_per_dwelling_sheet():
    assert {r[2] for r in _read("average_per_dwelling") if r[1] == "Medina"} == {""}

    def other_row(rows):
        next(r for r in rows[3:] if r[2] == "Adur")[4] = "-"
    with pytest.raises(ValueError, match=r"Average_Per_Dwelling: unknown class '-' on 'Adur'"):
        _read("average_per_dwelling", other_row)

    def other_sheet(rows):
        next(r for r in rows[3:] if r[2] == "Adur")[4] = "-"
    with pytest.raises(ValueError, match=r"inc_PP: unknown class '-' on 'Adur'"):
        _read("band_d_including_parish", other_sheet)
