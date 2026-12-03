import pytest

from loaders.sources import neso_generation_mix as neso

HEADER = "DATETIME," + ",".join(neso.COLUMNS.values()) + ",GAS_perc"


def _line(stamp: str, value: str = "1.0") -> str:
    return stamp + "," + ",".join([value] * len(neso.COLUMNS)) + ",50.0"


def test_csv_url_picks_the_one_csv():
    catalogue = {"result": {"resources": [{"url": "https://x/readme.pdf"}, {"url": "https://x/df_fuel_ckan.csv"}]}}
    assert neso.csv_url(catalogue) == "https://x/df_fuel_ckan.csv"


def test_csv_url_refuses_two_csvs():
    catalogue = {"result": {"resources": [{"url": "https://x/a.csv"}, {"url": "https://x/b.csv"}]}}
    with pytest.raises(ValueError, match="one CSV"):
        neso.csv_url(catalogue)


def test_parse_keeps_the_megawatt_columns_and_drops_percentages():
    rows = neso.parse(HEADER + "\n" + _line("2009-01-01T00:00:00", "246") + "\n")
    assert rows == [["2009-01-01T00:00:00"] + ["246"] * len(neso.COLUMNS)]


def test_parse_refuses_a_missing_column():
    with pytest.raises(ValueError, match="CARBON_INTENSITY"):
        neso.parse(HEADER.replace(",CARBON_INTENSITY", "") + "\n")


def test_parse_refuses_text_in_a_number():
    with pytest.raises(ValueError, match="not a plain number"):
        neso.parse(HEADER + "\n" + _line("2009-01-01T00:00:00", "n/a") + "\n")


def test_check_refuses_a_short_file(monkeypatch):
    monkeypatch.setattr(neso, "MINIMUM_ROWS", 3)
    with pytest.raises(ValueError, match="truncated"):
        neso.check([["2009-01-01T00:00:00"]])


def test_check_refuses_a_repeated_half_hour(monkeypatch):
    monkeypatch.setattr(neso, "MINIMUM_ROWS", 1)
    with pytest.raises(ValueError, match="repeated"):
        neso.check([["2009-01-01T00:00:00"], ["2009-01-01T00:00:00"]])


def test_check_refuses_a_late_start(monkeypatch):
    monkeypatch.setattr(neso, "MINIMUM_ROWS", 1)
    with pytest.raises(ValueError, match="should start"):
        neso.check([["2010-01-01T00:00:00"]])
