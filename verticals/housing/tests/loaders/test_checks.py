import re

import pytest

from loaders import checks, sheets


def test_check_unique_passes_when_keys_differ():
    checks.check_unique([["a", "1"], ["a", "2"]], key=[0, 1], label="code, year")


def test_check_unique_names_the_label_and_the_first_repeat():
    rows = [["a", "1", "x"], ["b", "1", "x"], ["a", "1", "y"]]
    with pytest.raises(ValueError, match=re.escape("repeated key (code, year): ('a', '1')")):
        checks.check_unique(rows, key=[0, 1], label="code, year")


def test_check_unique_only_looks_at_the_key_columns():
    checks.check_unique([["a", "1", "x"], ["a", "2", "x"]], key=[0, 1], label="code, year")


def _show(n):
    return f"P{n}"


def test_periods_accept_a_consecutive_run():
    checks.check_periods([3, 4, 5], noun="period", show=_show)


def test_periods_gap_names_both_sides():
    with pytest.raises(ValueError, match="gap in the periods between P4 and P6"):
        checks.check_periods([3, 4, 6], noun="period", show=_show)


def test_periods_first_must_match():
    with pytest.raises(ValueError, match="series should start at P2 but starts at P3"):
        checks.check_periods([3, 4], noun="period", show=_show, first=2)


def test_periods_count_must_match():
    with pytest.raises(ValueError, match=r"data holds 2 periods \(P3 to P4\), expected exactly 3"):
        checks.check_periods([3, 4], noun="period", show=_show, count=3)


def test_periods_newest_must_reach_the_floor_and_the_message_names_the_release():
    with pytest.raises(ValueError, match="newest period P4 is more than 2 before the release date 2026-01-01"):
        checks.check_periods([3, 4], noun="period", show=_show, newest_floor=5, release="2026-01-01", tolerance="2")


def test_minimum_rows_counts_only_matching_codes():
    codes = ["E06000001", "E07000001", "K02000001", "", "E12000001"]
    checks.check_minimum(codes, r"E0[6-9]\d{6}", minimum=2, where="5a", what="local authority")
    with pytest.raises(ValueError, match="5a: only 2 local authority rows, expected at least 3"):
        checks.check_minimum(codes, r"E0[6-9]\d{6}", minimum=3, where="5a", what="local authority")


def test_number_accepts_plain_decimals_and_blank():
    assert [checks.number(v, where="x") for v in ["12", "-3.5", "0.25", ""]] == ["12", "-3.5", "0.25", ""]


@pytest.mark.parametrize("bad", ["nan", "inf", "-inf", "1e5", "1E-3", "1,5", "0x10", "n/a", "1."])
def test_number_rejects_non_plain_text_naming_the_cell(bad):
    with pytest.raises(ValueError, match=r"Table 5a C3: .* is not a plain number"):
        checks.number(bad, where="Table 5a C3")


def test_cell_reference_is_public():
    assert sheets.cell_ref(0, 0) == "A1" and sheets.cell_ref(2, 27) == "AB3"
    assert sheets.column_letters(17) == "R"


def test_check_header_passes_on_an_exact_match():
    checks.check_header(["a", "b"], ["a", "b"], where="Sheet")


def test_check_header_names_the_first_position_that_differs_and_both_texts():
    with pytest.raises(ValueError, match=r"Sheet.*position 2.*'Totals'.*'Total'"):
        checks.check_header(["a", "Totals"], ["a", "Total"], where="Sheet")


def test_check_header_cut_short_names_the_position_it_stops_at():
    with pytest.raises(ValueError, match=r"Sheet.*position 3.*''.*'c'"):
        checks.check_header(["a", "b"], ["a", "b", "c"], where="Sheet")


def test_check_header_extra_column_raises():
    with pytest.raises(ValueError, match=r"Sheet.*position 3.*'c'.*''"):
        checks.check_header(["a", "b", "c"], ["a", "b"], where="Sheet")


def _codes(prefix, n):
    return [f"{prefix}{i:06d}" for i in range(n)]


def test_area_counts_pass_on_the_exact_set_and_ignore_repeats():
    codes = _codes("E01", 33_755) + _codes("W01", 1_917) + ["E01000000"]
    checks.check_area_counts(codes, checks.LSOA_2021, where="file")


def test_area_counts_raise_on_the_2011_england_count():
    codes = _codes("E01", 34_753) + _codes("W01", 1_917)
    with pytest.raises(ValueError, match=r"file.*E01.*34753.*33755"):
        checks.check_area_counts(codes, checks.LSOA_2021, where="file")


def test_area_counts_raise_on_a_missing_prefix():
    with pytest.raises(ValueError, match=r"file.*W01.*0.*1917"):
        checks.check_area_counts(_codes("E01", 33_755), checks.LSOA_2021, where="file")


def test_area_counts_raise_on_a_stray_prefix_unless_allowed():
    codes = _codes("E01", 33_755) + _codes("W01", 1_917) + ["S01000001"]
    with pytest.raises(ValueError, match=r"file.*S01"):
        checks.check_area_counts(codes, checks.LSOA_2021, where="file")
    checks.check_area_counts(codes, checks.LSOA_2021, where="file", allow={"S01"})
