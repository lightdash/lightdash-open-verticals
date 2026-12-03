import csv
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import govuk, planning_applications as pa
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "planning"
PS1 = FIXTURES / "ps1_sample.csv"
PS2 = FIXTURES / "ps2_sample.csv"
RELEASE = (1996, 4)
FIRST = (1996, 2)


def _raw(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="cp1252") as handle:
        return list(csv.reader(handle))


def _write(rows, path: Path, encoding="cp1252") -> Path:
    with path.open("w", newline="", encoding=encoding) as handle:
        csv.writer(handle, lineterminator="\r\n").writerows(rows)
    return path


def _out(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def _ps1(tmp_path, mutate=None):
    rows = _raw(PS1)
    if mutate:
        mutate(rows)
    return _write(rows, tmp_path / "ps1.csv")


def _ps2(tmp_path, mutate=None):
    rows = _raw(PS2)
    if mutate:
        mutate(rows)
    return _write(rows, tmp_path / "ps2.csv")


def convert1(source, tmp_path, **kw):
    kw.setdefault("release", RELEASE)
    kw.setdefault("min_areas", 2)
    kw.setdefault("first", FIRST)
    return pa.convert_ps1(source, tmp_path / "out1.csv", **kw)


def convert2(source, tmp_path, **kw):
    kw.setdefault("release", RELEASE)
    kw.setdefault("min_areas", 2)
    kw.setdefault("first", FIRST)
    return pa.convert_ps2(source, tmp_path / "out2.csv", **kw)


def _header_index(rows):
    return next(i for i, r in enumerate(rows) if r[0] == "Region")


# --- encoding, title rows, missing markers ---------------------------------------------------------------------------

def test_non_ascii_authority_name_survives_windows_1252_to_utf_8(tmp_path):
    assert "King’s Lynn and West Norfolk".encode("cp1252")[4:5] == b"\x92"  # the fixture really is cp1252
    assert b"\x92" in PS1.read_bytes()
    convert1(PS1, tmp_path)
    out = (tmp_path / "out1.csv").read_bytes()
    assert "King’s Lynn and West Norfolk".encode("utf-8") in out
    assert b"\x92" not in out and "â€™".encode("utf-8") not in out


def test_ps1_drops_three_title_rows_and_ps2_drops_two_by_finding_the_header(tmp_path):
    assert _header_index(_raw(PS1)) == 3 and _header_index(_raw(PS2)) == 2
    convert1(PS1, tmp_path)
    out1 = _out(tmp_path / "out1.csv")
    assert out1[0][:5] == ["region", "lpanm", "lpacd", "quarter", "area_level"]
    assert all(r[3] in ("1996 Q2", "1996 Q3", "1996 Q4") for r in out1[1:])
    convert2(PS2, tmp_path)
    out2 = _out(tmp_path / "out2.csv")
    assert out2[0] == ["region", "lpanm", "lpacd", "quarter", "area_level", "row_part", "development_type", "measure", "value"]


def test_a_different_number_of_title_rows_still_finds_the_header(tmp_path):
    def more_titles(rows):
        width = len(rows[0])
        rows[:0] = [["Another title"] + [""] * (width - 1), ["Notes follow"] + [""] * (width - 1)]
    out = convert1(_ps1(tmp_path, more_titles), tmp_path)
    assert out.rows == convert1(PS1, tmp_path).rows


def test_a_file_with_no_region_heading_raises(tmp_path):
    def rename(rows):
        rows[_header_index(rows)][0] = "Area"
    with pytest.raises(ValueError, match="no header row"):
        convert1(_ps1(tmp_path, rename), tmp_path)


def test_a_heading_cell_that_moved_raises_naming_it(tmp_path):
    def swap(rows):
        rows[_header_index(rows)][2] = "ONS code"
    with pytest.raises(ValueError, match=r"column 3.*LPACD.*ONS code"):
        convert1(_ps1(tmp_path, swap), tmp_path)


def test_two_dots_become_empty_and_never_zero(tmp_path):
    raw = _raw(PS1)
    assert any(".." in r for r in raw)
    convert1(PS1, tmp_path)
    out = _out(tmp_path / "out1.csv")
    assert not any(".." in r for r in out)
    # the first quarters have no value for the later permitted development columns
    assert any(cell == "" for r in out[1:] for cell in r[5:-1])
    dotted = [(i, j) for i, r in enumerate(raw[4:], 1) for j, c in enumerate(r) if c == ".." and r[2] == "E07000026" and r[3] == "1996 Q2"]
    assert dotted


# --- PS1 columns -----------------------------------------------------------------------------------------------------

def test_ps1_keeps_every_published_column_lower_case_with_underscores_and_adds_area_level(tmp_path):
    convert1(PS1, tmp_path)
    out = _out(tmp_path / "out1.csv")
    published = _raw(PS1)[3]
    assert len(out[0]) == len(published) + 1
    assert out[0][:6] == ["region", "lpanm", "lpacd", "quarter", "area_level", "applications_at_beginning_of_the_quarter"]
    assert out[0][-1] == "f_year"
    assert "pdr_large_householder_extension_prior_approval_not_required" in out[0]
    assert len(set(out[0])) == len(out[0])
    assert all(len(name) <= 300 and name == name.lower() and " " not in name and ";" not in name for name in out[0])


def test_ps1_schema_is_text_for_the_identifiers_and_whole_numbers_otherwise():
    schema = pa.ps1_schema(["region", "lpanm", "lpacd", "quarter", "area_level", "applications_received", "f_year"])
    assert dict(schema) == {"region": "STRING", "lpanm": "STRING", "lpacd": "STRING", "quarter": "STRING", "area_level": "STRING",
                            "applications_received": "INT64", "f_year": "STRING"}
    assert pa.PS2_SCHEMA[-1] == ("value", "INT64") and pa.PS2_SCHEMA[5] == ("row_part", "INT64")


def test_column_name_normalises_the_publishers_headings():
    assert pa.column_name("PDR; Offices to residential prior approval not required") == "pdr_offices_to_residential_prior_approval_not_required"
    assert pa.column_name("Determination applications received applications received") == "determination_applications_received_applications_received"
    assert pa.column_name("Applications accompanied by a Planning Performance Agreement (PPA)") == "applications_accompanied_by_a_planning_performance_agreement_ppa"
    assert pa.column_name("F_Year") == "f_year"
    assert pa.column_name("A & B") == "a_and_b"


def test_two_headings_that_normalise_to_the_same_name_raise(tmp_path):
    def clash(rows):
        h = rows[_header_index(rows)]
        h[10] = h[11].upper()  # two columns the models do not rely on
    with pytest.raises(ValueError, match="same column name"):
        convert1(_ps1(tmp_path, clash), tmp_path)


def test_ps1_text_and_numbers_are_checked(tmp_path):
    def spoil(rows):
        rows[_header_index(rows) + 1][5] = "1e3"
    with pytest.raises(ValueError, match=r"line 5.*1e3"):
        convert1(_ps1(tmp_path, spoil), tmp_path)


# --- area level ------------------------------------------------------------------------------------------------------

def test_area_level_comes_from_ons_prefixes():
    assert pa.area_level("E07000026", "Allerdale") == "local_authority"
    assert pa.area_level("E06000047", "Durham") == "local_authority"
    assert pa.area_level("E08000025", "Birmingham") == "local_authority"
    assert pa.area_level("E09000002", "Barking and Dagenham") == "local_authority"
    assert pa.area_level("E26000007", "Broads Authority") == "national_park"
    assert pa.area_level("E51000001", "London Legacy Development Corporation") == "development_corporation"
    assert pa.area_level("E10000003", "Cambridgeshire") == "county"
    assert pa.area_level("E92000001", "England") == "england"


def test_area_level_of_old_ministry_codes_comes_from_the_table():
    assert pa.area_level("A1340", "Wear Valley") == "local_authority"
    assert pa.area_level("H02000087", "Wear Valley") == "local_authority"
    assert pa.area_level("N0906", "Allerdale (within National Park boundaires)") == "other"
    assert pa.area_level("X9520", "Teeside Development Corporation") == "development_corporation"
    assert pa.area_level("E4608", "Birmingham excluding Development Corporation") == "other"


def test_area_level_of_rows_with_no_code_comes_from_the_name_table():
    assert pa.area_level("-", "Beverley") == "local_authority"
    assert pa.area_level("-", "Broads Authority") == "national_park"
    assert pa.area_level("-", "Merseyside") == "development_corporation"
    assert pa.area_level("-", "Birmingham pre Development Corporation") == "other"


def test_a_code_that_is_neither_ons_nor_in_the_table_raises():
    with pytest.raises(ValueError, match=r"Z9999.*Newtown"):
        pa.area_level("Z9999", "Newtown")


def test_an_unknown_name_with_no_code_raises():
    with pytest.raises(ValueError, match="Some new body"):
        pa.area_level("-", "Some new body")


def test_an_ons_code_with_an_unknown_prefix_raises():
    with pytest.raises(ValueError, match="E99000001"):
        pa.area_level("E99000001", "Somewhere")


def test_every_code_table_entry_has_one_level_and_a_known_level():
    levels = set(pa.LEVEL_BY_CODE.values()) | set(pa.LEVEL_BY_NAME.values())
    assert levels <= {"local_authority", "national_park", "development_corporation", "county", "england", "other"}
    assert not set(pa.LEVEL_BY_CODE) & {"-"}


def test_the_levels_in_the_fixture_follow_the_tables(tmp_path):
    convert1(PS1, tmp_path)
    out = _out(tmp_path / "out1.csv")
    by_code = {r[2]: r[4] for r in out[1:]}
    assert by_code["E07000112"] == "local_authority"
    assert by_code["E26000007"] == "national_park"
    assert by_code["N0906"] == "other"
    assert by_code["X9520"] == "development_corporation"


# --- repeated rows ---------------------------------------------------------------------------------------------------

def test_ps1_drops_the_known_identical_repeat_of_shepway(tmp_path):
    raw = _raw(PS1)
    shepway = [r for r in raw[4:] if r[1] == "Shepway"]
    assert len(shepway) == 6 and shepway[0] == shepway[1]  # the publisher lists each quarter twice
    result = convert1(PS1, tmp_path)
    out = _out(tmp_path / "out1.csv")
    assert sum(1 for r in out if r[1] == "Shepway") == 3
    assert result.dropped == 3
    assert len(out) - 1 == len(raw) - 4 - 3


def test_a_repeat_of_another_area_raises_naming_the_key(tmp_path):
    def repeat(rows):
        rows.append(list(next(r for r in rows if r[1] == "Allerdale" and r[3] == "1996 Q3")))
    with pytest.raises(ValueError, match=r"repeated key.*E07000026.*Allerdale.*1996 Q3"):
        convert1(_ps1(tmp_path, repeat), tmp_path)


def test_a_known_repeat_with_different_values_raises_on_ps1(tmp_path):
    def vary(rows):
        first = next(i for i, r in enumerate(rows) if r[1] == "Shepway")
        rows[first + 1] = list(rows[first + 1])
        rows[first + 1][5] = "9999"
    with pytest.raises(ValueError, match=r"repeated key.*Shepway"):
        convert1(_ps1(tmp_path, vary), tmp_path)


def test_ps2_keeps_both_rows_of_the_known_unresolved_repeats(tmp_path):
    raw = _raw(PS2)
    lakeland = [r for r in raw[3:] if r[1] == "South Lakeland (within National Park boundaires)" and r[2] == "-"]
    assert len(lakeland) == 6 and lakeland[0][4:] != lakeland[1][4:]
    result = convert2(PS2, tmp_path)
    out = _out(tmp_path / "out2.csv")
    kept = [r for r in out[1:] if r[1] == "South Lakeland (within National Park boundaires)" and r[6] == "grand_total" and r[7] == "decisions"]
    assert len(kept) == 6
    assert [r[5] for r in kept] == ["1", "2"] * 3
    assert result.dropped == 0


def test_a_third_copy_of_a_known_repeat_raises(tmp_path):
    def third(rows):
        rows.append(list(next(r for r in rows if r[1] == "South Lakeland (within National Park boundaires)")))
        rows[-1][4] = "123456"
    with pytest.raises(ValueError, match=r"repeated key.*South Lakeland"):
        convert2(_ps2(tmp_path, third), tmp_path)


def test_a_repeat_of_an_ordinary_area_raises_on_ps2(tmp_path):
    def repeat(rows):
        rows.append(list(next(r for r in rows if r[2] == "E07000146")))
    with pytest.raises(ValueError, match=r"repeated key.*E07000146"):
        convert2(_ps2(tmp_path, repeat), tmp_path)


# --- PS2 reshape -----------------------------------------------------------------------------------------------------

def test_ps2_reshapes_to_long_with_decisions_and_granted_for_each_development_type(tmp_path):
    convert2(PS2, tmp_path)
    out = _out(tmp_path / "out2.csv")
    raw = _raw(PS2)
    assert {r[6] for r in out[1:]} == set(pa.DEVELOPMENT_TYPES.values())
    assert {r[7] for r in out[1:]} == {"decisions", "granted"}
    assert {(r[1], r[4]) for r in out[1:]} >= {("Shepway", "local_authority"), ("Broads Authority", "national_park")}
    assert len(out) - 1 == (len(raw) - 3) * len(pa.DEVELOPMENT_TYPES) * 2
    source = next(r for r in raw[3:] if r[2] == "E07000146" and r[3] == "1996 Q2")
    for heading, measure in (("Total decisions; major dwellings (all)", "decisions"), ("Total granted; major dwellings (all)", "granted")):
        value = source[raw[2].index(heading)]
        got = [r for r in out[1:] if r[2] == "E07000146" and r[3] == "1996 Q2" and r[6] == "major_dwellings" and r[7] == measure]
        assert len(got) == 1 and got[0][8] == ("" if value == ".." else value)


def test_ps2_leaves_out_refused_timing_and_combined_columns():
    kept = {heading for heading, _ in pa.kept_headings()}
    assert "Total decisions; major dwellings (all)" in kept
    assert "Total granted; (other) householder developments (all)" in kept
    assert not any("refused" in h or "decided within" in h or "in time" in h or "excluding PAs" in h or "PAs only" in h for h in kept)
    assert not any("major & minor" in h for h in kept)


def test_every_development_type_has_a_published_name_and_the_names_are_plain_snake_case():
    assert pa.DEVELOPMENT_TYPES["major dwellings"] == "major_dwellings"
    assert pa.DEVELOPMENT_TYPES["minor dwellings"] == "minor_dwellings"
    assert pa.DEVELOPMENT_TYPES["(other) householder developments"] == "householder_developments"
    assert len(set(pa.DEVELOPMENT_TYPES.values())) == len(pa.DEVELOPMENT_TYPES)
    assert all(v == v.lower() and " " not in v and "(" not in v for v in pa.DEVELOPMENT_TYPES.values())


def test_a_new_development_type_heading_raises(tmp_path):
    def add(rows):
        h = rows[_header_index(rows)]
        h.append("Total decisions; major hovercraft depots (all)")
        for r in rows[_header_index(rows) + 1:]:
            r.append("0")
        for r in rows[:_header_index(rows)]:
            r.append("")
    with pytest.raises(ValueError, match="major hovercraft depots.*no mapping"):
        convert2(_ps2(tmp_path, add), tmp_path)


def test_a_new_granted_or_timing_variant_for_an_unknown_type_raises_too(tmp_path):
    def add(rows):
        i = _header_index(rows)
        rows[i].append("Total granted; minor hovercraft depots (excluding PAs)")
        for r in rows[i + 1:]:
            r.append("0")
        for r in rows[:i]:
            r.append("")
    with pytest.raises(ValueError, match="minor hovercraft depots"):
        convert2(_ps2(tmp_path, add), tmp_path)


def test_a_decisions_or_granted_heading_in_a_new_shape_raises(tmp_path):
    def add(rows):
        i = _header_index(rows)
        rows[i].append("Total decisions; major dwellings (provisional)")
        for r in rows[i + 1:]:
            r.append("0")
        for r in rows[:i]:
            r.append("")
    with pytest.raises(ValueError, match="provisional"):
        convert2(_ps2(tmp_path, add), tmp_path)


def test_a_published_column_that_has_gone_raises(tmp_path):
    def drop(rows):
        i = _header_index(rows)
        j = rows[i].index("Total granted; major dwellings (all)")
        for r in rows:
            del r[j]
    with pytest.raises(ValueError, match="Total granted; major dwellings .all.*missing"):
        convert2(_ps2(tmp_path, drop), tmp_path)


def test_ps2_wide_rows_and_non_numbers_raise_naming_the_line(tmp_path):
    def widen(rows):
        rows[5].append("x")
    with pytest.raises(ValueError, match=r"line 6 has 335 cells"):
        convert2(_ps2(tmp_path, widen), tmp_path)

    def spoil(rows):
        j = rows[_header_index(rows)].index("Total decisions; major dwellings (all)")
        rows[_header_index(rows) + 2][j] = "n/a"
    with pytest.raises(ValueError, match=r"line 5.*n/a"):
        convert2(_ps2(tmp_path, spoil), tmp_path)


# --- periods, release, staleness, regions, minimum ----------------------------------------------------------------------

def test_quarters_are_consecutive_and_end_at_the_release(tmp_path):
    result = convert1(PS1, tmp_path)
    assert result.newest == (1996, 4)
    assert convert2(PS2, tmp_path).newest == (1996, 4)


def test_a_missing_quarter_raises(tmp_path):
    def drop(rows):
        rows[:] = [r for r in rows if r[3] != "1996 Q3"]
    with pytest.raises(ValueError, match=r"gap in the quarters between 1996 Q2 and 1996 Q4"):
        convert1(_ps1(tmp_path, drop), tmp_path)


def test_the_series_must_start_where_it_should(tmp_path):
    with pytest.raises(ValueError, match=r"should start at 1995 Q4 but starts at 1996 Q2"):
        convert1(PS1, tmp_path, first=(1995, 4))


def test_newest_quarter_must_match_the_release(tmp_path):
    with pytest.raises(ValueError, match=r"newest quarter in the data is 1996 Q4.*release.*1997 Q1"):
        convert1(PS1, tmp_path, release=(1997, 1))
    with pytest.raises(ValueError, match=r"newest quarter in the data is 1996 Q4.*release.*1996 Q3"):
        convert2(PS2, tmp_path, release=(1996, 3))


def test_a_quarter_label_that_does_not_parse_raises(tmp_path):
    def spoil(rows):
        rows[_header_index(rows) + 1][3] = "1996 Q5"
    with pytest.raises(ValueError, match=r"line 5.*quarter.*1996 Q5"):
        convert1(_ps1(tmp_path, spoil), tmp_path)


def test_the_release_must_not_be_overdue():
    # the publisher has released within three months of quarter end, once as late as 16 January for a December quarter
    pa.check_current((2026, 2), date(2026, 10, 21))
    with pytest.raises(ValueError, match=r"newest quarter.*2026 Q2.*2026 Q3"):
        pa.check_current((2026, 2), date(2027, 1, 22))
    pa.check_current((2026, 3), date(2027, 1, 22))
    pa.check_current((2026, 2), date(2026, 12, 31))  # Q3 is not yet due
    with pytest.raises(ValueError, match=r"newest quarter.*2026 Q1.*2026 Q2"):
        pa.check_current((2026, 1), date(2026, 10, 22))
    pa.check_current((2026, 1), date(2026, 10, 21))


def test_an_unknown_region_raises(tmp_path):
    def spoil(rows):
        rows[_header_index(rows) + 1][0] = "Atlantis"
    with pytest.raises(ValueError, match=r"line 5.*region.*Atlantis"):
        convert1(_ps1(tmp_path, spoil), tmp_path)


def test_too_few_local_authorities_with_a_value_in_a_quarter_raises(tmp_path):
    with pytest.raises(ValueError, match=r"1996 Q2: only \d+ local authority value rows, expected at least 400"):
        convert1(PS1, tmp_path, min_areas=400)
    with pytest.raises(ValueError, match=r"only \d+ local authority value rows, expected at least 400"):
        convert2(PS2, tmp_path, min_areas=400)


def test_a_local_authority_with_only_blank_values_does_not_count(tmp_path):
    def blank(rows):
        i = _header_index(rows)
        for r in rows[i + 1:]:
            if r[1] == "Durham":
                r[4:-1] = [".."] * (len(r) - 5)
    convert1(PS1, tmp_path, min_areas=5)  # five local authorities carry values in every fixture quarter
    with pytest.raises(ValueError, match="only 4 local authority value rows, expected at least 5"):
        convert1(_ps1(tmp_path, blank), tmp_path, min_areas=5)


# --- finding the files and loading ---------------------------------------------------------------------------------

@pytest.fixture
def api(monkeypatch):
    page = json.loads((FIXTURES / "page.json").read_text())
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: page)


def _serve(monkeypatch, files, tmp):
    downloaded = []

    def download(url, target, **kw):
        downloaded.append(url)
        name = url.rsplit("/", 1)[1]
        source = files[name]
        return Path(shutil.copy(source, target))

    monkeypatch.setattr(pa.http, "download", download)
    monkeypatch.setattr(pa, "MIN_TIE_ROWS", 1)
    monkeypatch.setattr(pa, "MIN_AREAS_PS1", 2)
    monkeypatch.setattr(pa, "MIN_AREAS_PS2", 2)
    monkeypatch.setattr(pa, "FIRST_QUARTER_PS1", FIRST)
    monkeypatch.setattr(pa, "FIRST_QUARTER_PS2", FIRST)
    monkeypatch.setattr(pa, "_today", lambda: date(1997, 1, 5))
    monkeypatch.setattr(pa, "release_quarter", lambda name: RELEASE)
    # the fixtures are cut from the real files but are not the whole files, so the recorded differences are measured on them
    first = pa.convert_ps1(PS1, tmp / "m1.csv", release=RELEASE, min_areas=2, first=FIRST)
    second = pa.convert_ps2(PS2, tmp / "m2.csv", release=RELEASE, min_areas=2, first=FIRST)
    measured = pa.measure_tie_out(first.decided, second.decided)
    monkeypatch.setattr(pa, "TIE_OUT_EXCEPTIONS", {q: diff for q, (_, diff) in measured.items() if diff})
    monkeypatch.setattr(pa, "ONE_SIDED_AUTHORITIES", pa.measure_one_sided(first.areas, second.areas))
    return downloaded


FILES = {"PS1_data_-_open_data_table__202606_.csv": PS1, "PS2_data_-_open_data_table__202606_.csv": PS2}


def test_edition_is_the_year_and_month_in_the_file_names(api):
    assert pa.edition() == "202606"


def test_release_quarter_is_read_from_the_file_name():
    assert pa.release_quarter("PS1_data_-_open_data_table__202606_.csv") == (2026, 2)
    assert pa.release_quarter("PS2_data_-_open_data_table__202603_.csv") == (2026, 1)
    with pytest.raises(LookupError, match="names no quarter end"):
        pa.release_quarter("PS1_data_-_open_data_table__202607_.csv")
    with pytest.raises(LookupError, match="names no quarter end"):
        pa.release_quarter("something.csv")


def test_files_from_different_releases_raise(api, monkeypatch):
    page = json.loads((FIXTURES / "page.json").read_text())
    for a in page["details"]["attachments"]:
        if a["title"].startswith("District planning application statistics (PS2) - full"):
            a["filename"] = a["filename"].replace("202606", "202603")
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: page)
    with pytest.raises(ValueError, match="different releases"):
        pa.edition()


def test_load_writes_both_tables_and_chooses_the_full_datasets(api, monkeypatch, tmp_path):
    downloaded = _serve(monkeypatch, FILES, tmp_path)
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    loaded = pa.load(wh, tmp_path / "work")
    assert sorted(loaded) == ["planning_decisions", "planning_decisions_by_type"]
    # the page also lists last-four-quarters files and county files with similar titles
    assert sorted(u.rsplit("/", 1)[1] for u in downloaded) == sorted(FILES)
    assert loaded["planning_decisions"] == 30
    assert loaded["planning_decisions_by_type"] == 36 * len(pa.DEVELOPMENT_TYPES) * 2


def test_a_bad_second_file_means_nothing_is_replaced(api, monkeypatch, tmp_path):
    bad = _write([r for r in _raw(PS2) if r[3] != "1996 Q3"], tmp_path / "ps2_bad.csv")
    _serve(monkeypatch, {**FILES, "PS2_data_-_open_data_table__202606_.csv": bad}, tmp_path)
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match="gap in the quarters"):
        pa.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_late_publisher_fails_the_load_before_anything_is_replaced(api, monkeypatch, tmp_path):
    _serve(monkeypatch, FILES, tmp_path)
    monkeypatch.setattr(pa, "_today", lambda: date(1997, 8, 1))
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match="1996 Q4.*1997 Q1"):
        pa.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_missing_file_raises_before_anything_is_replaced(monkeypatch, tmp_path):
    page = json.loads((FIXTURES / "page.json").read_text())
    page["details"]["attachments"] = [a for a in page["details"]["attachments"] if "(PS2) - full" not in a["title"]]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: page)
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(LookupError, match="PS2"):
        pa.load(wh, tmp_path / "work")
    assert wh.tables == {}


# --- fix round 1 -------------------------------------------------------------------------------------------------------

def _decided(**by_quarter):
    return {("E07000026", "Allerdale", q.replace("_", " ")): v for q, v in by_quarter.items()}


def test_the_tie_out_passes_when_the_two_files_agree():
    pa.check_tie_out(_decided(**{"2020_Q1": 100}), _decided(**{"2020_Q1": 100}), min_rows=1)


def test_a_quarter_outside_the_exceptions_that_differs_raises_naming_the_difference():
    with pytest.raises(ValueError, match=r"differ by 1 in 2020 Q1.*not in TIE_OUT_EXCEPTIONS"):
        pa.check_tie_out(_decided(**{"2020_Q1": 100}), _decided(**{"2020_Q1": 101}), min_rows=1)


def test_a_quarter_in_the_exceptions_must_differ_by_exactly_its_recorded_amount():
    assert pa.TIE_OUT_EXCEPTIONS[2010 * 4 + 1] == -17
    pa.check_tie_out(_decided(**{"2010_Q2": 100}), _decided(**{"2010_Q2": 83}), min_rows=1)
    with pytest.raises(ValueError, match=r"2010 Q2.*recorded as -17.*measured -10"):
        pa.check_tie_out(_decided(**{"2010_Q2": 100}), _decided(**{"2010_Q2": 90}), min_rows=1)
    with pytest.raises(ValueError, match=r"2010 Q2.*recorded as -17.*measured 0"):
        pa.check_tie_out(_decided(**{"2010_Q2": 100}), _decided(**{"2010_Q2": 100}), min_rows=1)


def _areas(**by_quarter):
    return {q.replace("_", " "): set(codes) for q, codes in by_quarter.items()}


def test_authorities_with_a_value_in_only_one_file_must_match_the_recorded_count():
    pa.check_one_sided(_areas(**{"2020_Q1": ["E1", "E2"]}), _areas(**{"2020_Q1": ["E1", "E2"]}))
    with pytest.raises(ValueError, match=r"2020 Q1.*1 local authority codes.*only one file.*recorded 0"):
        pa.check_one_sided(_areas(**{"2020_Q1": ["E1", "E2"]}), _areas(**{"2020_Q1": ["E1"]}))
    with pytest.raises(ValueError, match=r"2020 Q1.*1 local authority codes.*recorded 0"):
        pa.check_one_sided(_areas(**{"2020_Q1": ["E1"]}), _areas(**{"2020_Q1": ["E1", "E3"]}))


def test_a_recorded_one_sided_quarter_must_match_exactly():
    assert pa.ONE_SIDED_AUTHORITIES[2010 * 4 + 1] == 6  # 2010 Q2: six authorities PS1 leaves blank
    six = [f"E{i}" for i in range(6)]
    pa.check_one_sided(_areas(**{"2010_Q2": ["E9"]}), _areas(**{"2010_Q2": ["E9", *six]}))
    with pytest.raises(ValueError, match=r"2010 Q2.*5 local authority codes.*recorded 6"):
        pa.check_one_sided(_areas(**{"2010_Q2": ["E9"]}), _areas(**{"2010_Q2": ["E9", *six[:5]]}))
    with pytest.raises(ValueError, match=r"2010 Q2.*0 local authority codes.*recorded 6"):
        pa.check_one_sided(_areas(**{"2010_Q2": ["E9"]}), _areas(**{"2010_Q2": ["E9"]}))


def test_the_one_sided_table_covers_the_quarters_where_the_files_disagree_about_who_is_in_them():
    assert all(1996 * 4 + 1 <= q <= 2014 * 4 for q in pa.ONE_SIDED_AUTHORITIES)
    assert all(count > 0 for count in pa.ONE_SIDED_AUTHORITIES.values())


def test_the_tie_out_needs_enough_rows_in_common():
    with pytest.raises(ValueError, match=r"2020 Q1.*only 1 authorities.*at least 285"):
        pa.check_tie_out(_decided(**{"2020_Q1": 100}), _decided(**{"2020_Q1": 100}))


def test_the_exceptions_table_is_every_quarter_from_1996_q2_to_2014_q1_with_its_measured_difference():
    numbers = sorted(pa.TIE_OUT_EXCEPTIONS)
    assert numbers[0] == 1996 * 4 + 1 and numbers[-1] == 2014 * 4 and numbers == list(range(numbers[0], numbers[-1] + 1))
    assert pa.TIE_OUT_EXCEPTIONS[2010 * 4 + 1] == -17  # 2010 Q2: PS2 minus PS1 over authorities with a value in both


def test_a_blank_in_ps1_is_left_out_of_the_tie_out_rather_than_counted_as_zero(tmp_path):
    result = convert1(PS1, tmp_path)
    assert all(v is not None for v in result.decided.values())


def test_the_ps2_result_carries_grand_total_decisions_for_the_tie_out(tmp_path):
    result = convert2(PS2, tmp_path)
    raw = _raw(PS2)
    source = next(r for r in raw[3:] if r[2] == "E07000146" and r[3] == "1996 Q2")
    assert result.decided[("E07000146", "King\u2019s Lynn and West Norfolk", "1996 Q2")] == int(source[raw[2].index("Total decisions; grand total (all)")])
    assert not any(key[0] == "-" for key in result.decided)


def test_a_local_authority_name_under_two_codes_in_one_quarter_raises(tmp_path):
    def spoil(rows):
        for r in rows:
            if r[1] == "Barking and Dagenham" and r[3] == "1996 Q3":
                r[2] = "E07000026"
    with pytest.raises(ValueError, match=r"1996 Q3.*E07000026.*two names"):
        convert1(_ps1(tmp_path, spoil), tmp_path)

    def split(rows):
        row = list(next(r for r in rows if r[1] == "Allerdale" and r[3] == "1996 Q3"))
        row[2] = "E07000999"
        rows.append(row)
    with pytest.raises(ValueError, match=r"1996 Q3.*Allerdale.*two codes"):
        convert1(_ps1(tmp_path, split), tmp_path)


def test_a_documented_identity_exception_is_allowed(tmp_path, monkeypatch):
    def split(rows):
        row = list(next(r for r in rows if r[1] == "Allerdale" and r[3] == "1996 Q3"))
        row[2] = "E07000999"
        rows.append(row)
    monkeypatch.setattr(pa, "IDENTITY_EXCEPTIONS", {"E07000999"})
    monkeypatch.setitem(pa.LEVEL_BY_CODE, "E07000999", "local_authority")
    convert1(_ps1(tmp_path, split), tmp_path)


def test_the_known_south_lakeland_pair_is_not_an_identity_error(tmp_path):
    convert1(PS1, tmp_path)  # one name under two codes, but at level other


def test_every_kept_heading_loads_the_value_in_its_source_cell(tmp_path):
    convert2(PS2, tmp_path)
    out = _out(tmp_path / "out2.csv")
    raw = _raw(PS2)
    header = raw[2]
    for source in raw[3:]:
        if source[1] in ("South Lakeland (within National Park boundaires)",):
            continue  # the repeated rows are checked on their own below
        rows = {(r[6], r[7]): r[8] for r in out[1:] if (r[2], r[1], r[3]) == (source[2], source[1], source[3])}
        assert len(rows) == len(pa.DEVELOPMENT_TYPES) * 2
        for heading, (name, measure) in pa.kept_headings():
            cell = source[header.index(heading)]
            assert rows[(name, measure)] == ("" if cell == ".." else cell), (source[1], source[3], heading)


def test_the_two_parts_of_a_repeated_row_load_their_own_values_in_file_order(tmp_path):
    convert2(PS2, tmp_path)
    out = _out(tmp_path / "out2.csv")
    raw = _raw(PS2)
    column = raw[2].index("Total decisions; grand total (all)")
    sources = [r for r in raw[3:] if r[1] == "South Lakeland (within National Park boundaires)" and r[3] == "1996 Q2"]
    got = [(r[5], r[8]) for r in out[1:] if r[1] == "South Lakeland (within National Park boundaires)" and r[3] == "1996 Q2"
           and r[6] == "grand_total" and r[7] == "decisions"]
    assert got == [("1", sources[0][column]), ("2", sources[1][column])]


def test_the_ordinary_rows_are_part_one_and_the_key_with_row_part_is_unique(tmp_path):
    convert2(PS2, tmp_path)
    out = _out(tmp_path / "out2.csv")[1:]
    assert {r[5] for r in out} == {"1", "2"}
    assert all(r[5] == "1" for r in out if r[1] != "South Lakeland (within National Park boundaires)")
    keys = [(r[2], r[1], r[3], r[5], r[6], r[7]) for r in out]
    assert len(keys) == len(set(keys))


def test_two_identical_rows_of_a_known_pair_raise_as_a_true_duplicate(tmp_path):
    def same(rows):
        pair = [i for i, r in enumerate(rows) if r[1] == "South Lakeland (within National Park boundaires)" and r[3] == "1996 Q2"]
        rows[pair[1]] = list(rows[pair[0]])
    with pytest.raises(ValueError, match=r"two identical rows.*South Lakeland.*1996 Q2"):
        convert2(_ps2(tmp_path, same), tmp_path)


def test_ps1_has_no_row_part_because_it_has_no_such_pairs(tmp_path):
    convert1(PS1, tmp_path)
    assert "row_part" not in _out(tmp_path / "out1.csv")[0]


def test_the_row_parts_are_documented_for_each_known_pair():
    assert set(pa.ROW_PARTS) == pa.DIFFERENT_REPEATS
    assert all(text.strip() for text in pa.ROW_PARTS.values())


def test_every_development_type_name_follows_from_its_label_by_the_stated_rule():
    exceptions = {"(other) total": "other_total"}
    for label, name in pa.DEVELOPMENT_TYPES.items():
        assert name == exceptions.get(label, pa.development_type_name(label)), label


def test_the_development_type_rule():
    assert pa.development_type_name("major offices R&D light industry") == "major_offices_rd_light_industry"
    assert pa.development_type_name("(other) householder developments") == "householder_developments"
    assert pa.development_type_name("(other) listed building consents (to alter or extend)") == "listed_building_consents_to_alter_or_extend"
    assert pa.development_type_name("grand total") == "grand_total"


def test_a_grand_total_that_is_not_the_sum_of_the_three_totals_raises_naming_the_row(tmp_path):
    def spoil(rows):
        j = rows[2].index("Total decisions; grand total (all)")
        row = next(r for r in rows[3:] if r[2] == "E07000146" and r[3] == "1996 Q3")
        row[j] = str(int(row[j]) + 1)
    with pytest.raises(ValueError, match=r"grand_total.*decisions.*King.s Lynn.*1996 Q3.*sum of"):
        convert2(_ps2(tmp_path, spoil), tmp_path)


def _consistent(rows):
    """Make the publisher's totals equal the sum of their parts on every row, so a test can spoil one row."""
    header = rows[2]
    for row in rows[3:]:
        for measure in pa.MEASURES:
            def cell(name):
                label = next(label for label, n in pa.DEVELOPMENT_TYPES.items() if n == name)
                return header.index(f"Total {measure}; {label} (all)")
            sums = {}
            for total, parts in pa.TOTAL_PARTS.items():
                sums[total] = sum(int(row[cell(p)]) for p in parts if row[cell(p)] != "..")
                row[cell(total)] = str(sums[total])
            row[cell("grand_total")] = str(sum(sums.values()))


def test_specific_types_must_add_up_to_the_totals_from_the_first_quarter_the_rule_applies(tmp_path):
    def spoil(rows):
        _consistent(rows)
        j = rows[2].index("Total decisions; major dwellings (all)")
        row = next(r for r in rows[3:] if r[2] == "E07000146" and r[3] == "1996 Q3")
        row[j] = str(int(row[j]) + 1) if row[j] != ".." else "1"
    convert2(_ps2(tmp_path, _consistent), tmp_path, totals_from=(1996, 2))
    with pytest.raises(ValueError, match=r"major_total decisions.*King.s Lynn.*1996 Q3.*not the sum of its development types"):
        convert2(_ps2(tmp_path, spoil), tmp_path, totals_from=(1996, 2))
    convert2(_ps2(tmp_path, spoil), tmp_path)  # before 2000 Q1 the publisher's own totals and types disagree, so no check


def test_the_real_totals_rule_starts_in_2000_q1():
    assert pa.TOTALS_FROM == (2000, 1)
    assert pa.TOTAL_PARTS["major_total"][-1] == "public_service_infrastructure_developments"
    assert "major_technical_details_consent" not in sum(pa.TOTAL_PARTS.values(), [])


def test_text_that_was_utf_8_read_as_windows_1252_raises(tmp_path):
    text = PS1.read_bytes().decode("cp1252")
    wrong = tmp_path / "ps1_utf8.csv"
    wrong.write_bytes(text.encode("utf-8"))
    with pytest.raises(ValueError, match=r"mojibake|garbled"):
        convert1(wrong, tmp_path)
    wrong2 = tmp_path / "ps2_utf8.csv"
    wrong2.write_bytes(PS2.read_bytes().decode("cp1252").encode("utf-8"))
    with pytest.raises(ValueError, match=r"mojibake|garbled"):
        convert2(wrong2, tmp_path)


def test_a_file_with_a_utf_8_byte_order_mark_is_rejected_on_purpose(tmp_path):
    bom = tmp_path / "bom.csv"
    bom.write_bytes(b"\xef\xbb\xbf" + PS1.read_bytes())
    with pytest.raises(ValueError, match="byte order mark"):
        convert1(bom, tmp_path)


def test_ps1_headings_the_models_rely_on_are_checked_by_name(tmp_path):
    for heading in ("Applications received", "Applications decided", "Application decisions delegated", "PDR; Offices to residential granted"):
        def rename(rows, heading=heading):
            rows[_header_index(rows)][rows[_header_index(rows)].index(heading)] = heading + " (new)"
        with pytest.raises(ValueError, match=f"column {heading!r} is missing"):
            convert1(_ps1(tmp_path, rename), tmp_path)


def test_load_runs_the_tie_out_and_stops_before_replacing_anything(api, monkeypatch, tmp_path):
    def bump(rows):  # PS1 1996 Q3 ties with PS2 in the fixtures and is not in the exceptions, so one extra decision must stop the load
        j = rows[3].index("Applications decided")
        row = next(r for r in rows[4:] if r[2] == "E07000146" and r[3] == "1996 Q3")
        row[j] = str(int(row[j]) + 1)
    bumped = _write([*(r for r in _ps1_rows(bump))], tmp_path / "ps1_bumped.csv")
    _serve(monkeypatch, {**FILES, "PS1_data_-_open_data_table__202606_.csv": bumped}, tmp_path)
    assert 1996 * 4 + 2 not in pa.TIE_OUT_EXCEPTIONS
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match=r"differ by -1 in 1996 Q3.*not in TIE_OUT_EXCEPTIONS"):
        pa.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_load_runs_the_one_sided_check_and_stops_before_replacing_anything(api, monkeypatch, tmp_path):
    _serve(monkeypatch, FILES, tmp_path)
    recorded = dict(pa.ONE_SIDED_AUTHORITIES)
    recorded[1996 * 4 + 2] = recorded.get(1996 * 4 + 2, 0) + 1  # 1996 Q3 recorded one higher than the fixtures measure
    monkeypatch.setattr(pa, "ONE_SIDED_AUTHORITIES", recorded)
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match=r"1996 Q3: \d+ local authority codes.*recorded \d+"):
        pa.load(wh, tmp_path / "work")
    assert wh.tables == {}


def _ps1_rows(mutate):
    rows = _raw(PS1)
    mutate(rows)
    return rows


def test_a_total_that_is_not_blank_or_zero_must_not_sit_over_blank_types(tmp_path):
    def blank(rows):
        _consistent(rows)
        row = next(r for r in rows[3:] if r[2] == "E07000146" and r[3] == "1996 Q3")
        for p in pa.TOTAL_PARTS["minor_total"]:
            label = next(label for label, n in pa.DEVELOPMENT_TYPES.items() if n == p)
            row[rows[2].index(f"Total decisions; {label} (all)")] = ".."
    with pytest.raises(ValueError, match=r"minor_total decisions.*King.s Lynn.*1996 Q3.*every development type is blank"):
        convert2(_ps2(tmp_path, blank), tmp_path, totals_from=(1996, 2))


def test_a_zero_or_blank_total_over_blank_types_is_skipped(tmp_path):
    def blank(rows):
        _consistent(rows)
        row = next(r for r in rows[3:] if r[2] == "E07000146" and r[3] == "1996 Q3")
        j = rows[2].index("Total decisions; minor total (all)")
        for p in pa.TOTAL_PARTS["minor_total"]:
            label = next(label for label, n in pa.DEVELOPMENT_TYPES.items() if n == p)
            row[rows[2].index(f"Total decisions; {label} (all)")] = ".."
        row[j] = "0"
        row[rows[2].index("Total decisions; grand total (all)")] = str(
            int(row[rows[2].index("Total decisions; major total (all)")]) + int(row[rows[2].index("Total decisions; (other) total (all)")]))
    convert2(_ps2(tmp_path, blank), tmp_path, totals_from=(1996, 2))
