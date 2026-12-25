from datetime import date

import pytest

from loaders.sources import vacant_dwellings as vd

ALL_TITLE = vd.SHEETS["All_vacants"][1] + " [note 1]"
LONG_TITLE = vd.SHEETS["All_long_term_vacants"][1] + " [note 1]"
DATES = ["01/11/2004", "10/10/2005", "09/10/2006"]


@pytest.fixture(autouse=True)
def small_fixture(monkeypatch):
    """The sample holds two authorities, not the 290 the real guard demands."""
    monkeypatch.setattr(vd, "MIN_YEAR_VALUES", 2)


def _sheet(title, england, a, b):
    return [
        [title, "", "", "", "", ""],
        ["This worksheet contains one table.", "", "", "", "", ""],
        ["Geography type", "ONS code", "Area", *DATES],
        ["Country", "E92000001", "England", *england],
        ["Region", "E12000001", "North East", *england],
        ["Unitary authority", "E06000001", "Hartlepool", *a],
        ["Non-metropolitan district", "E07000157", "Alnwick", *b],
    ]


def _all():
    return _sheet(ALL_TITLE, [30.0, 31.0, 32.0], [10.0, 11.0, 12.0], [20.0, 20.0, 20.0])


def _long():
    return _sheet(LONG_TITLE, [12.0, 13.0, 14.0], [4.0, 5.0, 6.0], [8.0, 8.0, 8.0])


def test_reads_long_rows():
    rows = vd.read_vacants(_all(), "All_vacants")
    assert rows[0] == ["E92000001", "England", "england", "2004-11-01", "all_vacant", "30"]
    assert ["E07000157", "Alnwick", "local_authority", "2006-10-09", "all_vacant", "20"] in rows
    assert {r[2] for r in rows} == {"england", "region", "local_authority"}


def test_not_available_is_empty(monkeypatch):
    monkeypatch.setattr(vd, "MIN_YEAR_VALUES", 1)
    sheet = _all()
    sheet[6][5] = "[x]"
    rows = vd.read_vacants(sheet, "All_vacants")
    assert ["E07000157", "Alnwick", "local_authority", "2006-10-09", "all_vacant", ""] in rows


def test_the_columns_before_the_years_are_checked():
    # The layout before the October 2026 count had no geography type column; a sheet shaped like that must not load.
    sheet = _all()
    old = sheet[:2] + [row[1:] for row in sheet[2:]]
    with pytest.raises(ValueError, match="Geography type"):
        vd.read_vacants(old, "All_vacants")


def test_title_must_match():
    sheet = _all()
    sheet[0][0] = "Something else"
    with pytest.raises(ValueError):
        vd.read_vacants(sheet, "All_vacants")


def test_year_gap_raises():
    sheet = _all()
    sheet[2][5] = "01/10/2008"
    with pytest.raises(ValueError, match="year"):
        vd.read_vacants(sheet, "All_vacants")


def test_bad_date_heading_raises():
    sheet = _all()
    sheet[2][4] = "2005"
    with pytest.raises(ValueError, match="count date"):
        vd.read_vacants(sheet, "All_vacants")


def test_text_value_raises():
    sheet = _all()
    sheet[5][3] = "lots"
    with pytest.raises(ValueError):
        vd.read_vacants(sheet, "All_vacants")


def test_too_few_authorities_raises(monkeypatch):
    monkeypatch.setattr(vd, "MIN_YEAR_VALUES", 3)
    with pytest.raises(ValueError):
        vd.read_vacants(_all(), "All_vacants")


def test_long_term_above_all_raises():
    rows = vd.read_vacants(_all(), "All_vacants")
    long = _long()
    long[5][3] = 99.0
    rows += vd.read_vacants(long, "All_long_term_vacants")
    with pytest.raises(ValueError, match="long-term"):
        vd.check_long_term_within_all(rows)


def test_england_must_add_up():
    rows = vd.read_vacants(_all(), "All_vacants")
    vd.check_england_adds_up(rows)
    sheet = _all()
    sheet[3][3] = 300.0
    with pytest.raises(ValueError, match="add up"):
        vd.check_england_adds_up(vd.read_vacants(sheet, "All_vacants"))


@pytest.mark.parametrize("newest, today, ok", [
    (date(2025, 10, 6), date(2026, 12, 3), True),
    (date(2024, 10, 7), date(2026, 6, 30), True),
    (date(2024, 10, 7), date(2026, 7, 1), False),
])
def test_check_current(newest, today, ok):
    if ok:
        vd.check_current(newest, today)
    else:
        with pytest.raises(ValueError, match="late publisher"):
            vd.check_current(newest, today)
