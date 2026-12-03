import pytest

from loaders.sources import council_tax_levels as lev, mhclg


def test_a_financial_year_is_shown_in_the_short_form():
    assert mhclg.show_year(2025) == "2025-26"
    assert mhclg.show_year(1999) == "1999-00"


def test_the_start_of_a_financial_year_label_is_read():
    assert mhclg.year_start("2025-26") == 2025
    assert mhclg.year_start("1999-00") == 1999
    with pytest.raises(ValueError, match="2025-27"):
        mhclg.year_start("2025-27")


def test_the_council_tax_loader_uses_the_shared_year_helpers():
    assert lev.financial_year is mhclg.financial_year
    assert mhclg.financial_year("1999 to 2000") == "1999-00"


@pytest.mark.parametrize("code,level", [
    ("E92000001", "england"), ("E10000016", "county"), ("E11000001", "county"), ("E12000001", "region"),
    ("E06000022", "local_authority"), ("E07000238", "local_authority"), ("E08000001", "local_authority"),
    ("E09000002", "local_authority"),
])
def test_level_follows_the_code_prefix(code, level):
    assert mhclg.area_level(code, "x") == level


def test_a_code_with_an_unknown_prefix_raises():
    with pytest.raises(ValueError, match="W06000001"):
        mhclg.area_level("W06000001", "Anglesey")


@pytest.mark.parametrize("name", ["Unitary Authorities", "London Boroughs", "Metropolitan Districts",
                                  "Shire Districts", "Non-metropolitan Districts"])
def test_group_rows_without_a_code_are_other(name):
    assert mhclg.area_level("", name) == "other"


def test_england_without_a_code_is_england():
    assert mhclg.area_level("", "England") == "england"


def test_a_code_less_name_is_decided_by_an_explicit_table():
    assert mhclg.area_level("", "York") == "local_authority"  # abolished council: no code until the 1996 unitary
    assert mhclg.area_level("", "Aycliffe") == "other"  # new-town development corporation
    assert mhclg.area_level("", "Greater London Council") == "other"
    assert mhclg.area_level("", "Telford") == "other"  # unclear: never has a code, kept out of local authority sums
    assert mhclg.area_level("", "Basildon") == "other"  # the second Basildon row beside the coded council


def test_every_code_less_name_in_the_table_has_a_known_category():
    assert set(mhclg.CODELESS.values()) <= set(mhclg.CODELESS_LEVEL)
    assert len(mhclg.CODELESS) == 75


def test_a_code_less_name_that_is_not_in_the_table_raises_even_with_a_publisher_code():
    with pytest.raises(ValueError, match="'Mystery Total'"):
        mhclg.area_level("", "Mystery Total")
    with pytest.raises(ValueError, match="'Atlantis'"):
        mhclg.area_level("", "Atlantis")


def test_every_period_needs_a_minimum_number_of_local_authorities_with_a_value():
    values = {"2024-25": {f"E0700000{i}" for i in range(5)}, "2025-26": {"E07000001"}}
    with pytest.raises(ValueError, match=r"x 2025-26: only 1 local authority value rows, expected at least 3"):
        mhclg.check_period_values(values, minimum=3, where="x")
    mhclg.check_period_values({"2024-25": values["2024-25"]}, minimum=3, where="x")


def test_a_heading_is_compared_without_case_spaces_or_line_breaks():
    assert mhclg.heading(" Former\nONS  code ") == "former ons code"
    assert mhclg.heading("Net Additions [note 3]") == "net additions"
