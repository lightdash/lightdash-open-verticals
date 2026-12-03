import pytest

from loaders.sources import rte_eco2mix as rte

NATIONAL_HEADER = ("date;heure;date_heure;consommation;prevision_j1;prevision_j;fioul;charbon;gaz;nucleaire;eolien;solaire;"
                   "hydraulique;pompage;bioenergies;ech_physiques;taux_co2;ech_comm_angleterre;ech_comm_espagne;"
                   "ech_comm_italie;ech_comm_suisse;ech_comm_allemagne_belgique")
REGIONAL_HEADER = ("date;heure;date_heure;code_insee_region;libelle_region;consommation;thermique;nucleaire;eolien;solaire;"
                   "hydraulique;pompage;bioenergies;ech_physiques")


def test_national_rows_keep_half_hours_and_drop_unfilled():
    text = NATIONAL_HEADER + "\n" + "\n".join([
        "2026-08-31;23:30;2026-08-31T21:30:00+00:00;42000;42850;42250;80;0;900;31000;4000;0;5000;-200;700;-6000;18;-1479;-2039;-3298;747;1315",
        "2026-08-31;23:45;2026-08-31T21:45:00+00:00;;42850;42250;;;;;;;;;;;;-1479;-2039;-3298;747;1315",
        "2026-09-01;00:15;2026-08-31T22:15:00+00:00;41000;1;1;1;1;1;1;1;1;1;1;1;1;1;1;1;1;1;1",
    ])
    rows = rte.national_rows(text, source="consolidated")
    assert len(rows) == 1
    assert rows[0][:3] == ["2026-08-31T21:30:00+00:00", "consolidated", "42000"]
    assert rows[0][-1] == "1315"


def test_national_rows_read_columns_by_name_not_position():
    header = "consommation;date_heure;heure;date;" + ";".join(NATIONAL_HEADER.split(";")[4:])
    text = header + "\n42000;2026-08-31T21:30:00+00:00;23:30;2026-08-31;1;2;3;4;5;6;7;8;9;10;11;12;13;14;15;16;17;18\n"
    row = rte.national_rows(text, source="realtime")[0]
    assert row[:5] == ["2026-08-31T21:30:00+00:00", "realtime", "42000", "1", "2"]


def test_national_rows_raise_when_a_column_is_missing():
    text = "date;heure;date_heure;consommation\n2026-08-31;23:30;2026-08-31T21:30:00+00:00;42000\n"
    with pytest.raises(ValueError, match="prevision_j1"):
        rte.national_rows(text, source="consolidated")


def test_cells_published_as_nd_or_dash_become_empty():
    assert rte.clean("ND") == ""
    assert rte.clean("-") == ""
    assert rte.clean(' "376" ') == "376"


def test_a_whole_number_published_with_a_decimal_point_loads_as_an_integer():
    assert rte.clean("376.0") == "376"


def test_a_cell_that_is_not_a_number_raises():
    with pytest.raises(ValueError, match="not a plain number"):
        rte.clean("12e3", where="national, 2026-01-01, gaz")


def test_regional_rows_carry_region_code_and_name():
    text = REGIONAL_HEADER + "\n2026-08-31;23:30;2026-08-31T21:30:00+00:00;76;Occitanie;3805;1;1257;376;2;1167;0;68;934\n"
    assert rte.regional_rows(text, source="consolidated") == [
        ["2026-08-31T21:30:00+00:00", "consolidated", "76", "Occitanie", "3805", "1", "1257", "376", "2", "1167", "0",
         "68", "934"]]


def test_regional_guard_raises_unless_twelve_regions():
    with pytest.raises(ValueError, match="12 regions"):
        rte.check_regions([["t", "consolidated", "76", "Occitanie"]])


def test_the_hour_that_does_not_exist_on_a_spring_clock_change_is_dropped():
    # RTE publishes 02:00 to 02:59 local on the day the clocks go forward, under the same instants as 03:00 to 03:59.
    filler = ";".join(["1"] * 18)
    text = NATIONAL_HEADER + "\n" + "\n".join([
        f"2026-03-29;02:30;2026-03-29T01:30:00+00:00;54750;{filler}",
        f"2026-03-29;03:30;2026-03-29T01:30:00+00:00;53875;{filler}",
    ])
    rows = rte.national_rows(text, source="consolidated")
    assert [row[2] for row in rows] == ["53875"]


def test_regional_rows_drop_the_hour_that_does_not_exist():
    text = REGIONAL_HEADER + "\n" + "\n".join([
        "2026-03-29;02:00;2026-03-29T01:00:00+00:00;76;Occitanie;1;1;1;1;1;1;1;1;1",
        "2026-03-29;03:00;2026-03-29T01:00:00+00:00;76;Occitanie;2;1;1;1;1;1;1;1;1",
    ])
    assert [row[4] for row in rte.regional_rows(text, source="consolidated")] == ["2"]
