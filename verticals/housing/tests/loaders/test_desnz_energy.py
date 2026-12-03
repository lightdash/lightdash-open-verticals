import copy
import csv
import io
import json
import shutil
from pathlib import Path

import pytest

from loaders.sources import desnz_energy as energy, govuk
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "energy"
# The real header and 60 real rows of each stacked LSOA file (Windows-1252, CRLF, as published): for every year
# 2010 to 2024 the first English, Scottish and Welsh row and the Unallocated row, except that 2015 takes the
# first row with no figures where there is one.
SAMPLE = {
    "electricity": SAMPLES / "elec_domestic_LSOA_stacked_sample.csv",
    "gas": SAMPLES / "gas_domestic_LSOA_stacked_sample.csv",
}
SMALL = {"E01": 1, "W01": 1}
ELECTRICITY_URL = "https://assets.publishing.service.gov.uk/media/694295f4fdbd8404f9e1f200/elec_domestic_LSOA_stacked_2010-2024.csv"
GAS_URL = "https://assets.publishing.service.gov.uk/media/69457a1372075a1d4a508995/gas_domestic_LSOA_stacked_2010-2024.csv"


@pytest.fixture
def api(monkeypatch):
    served = {
        energy.PAGES["electricity"]: json.loads((SAMPLES / "stacked_electricity_page.json").read_text()),
        energy.PAGES["gas"]: json.loads((SAMPLES / "stacked_gas_page.json").read_text()),
    }

    def fake(url, **kwargs):
        return copy.deepcopy(served[url.removeprefix(govuk.API)])

    monkeypatch.setattr(govuk.http, "get_json", fake)
    return served


def _text(fuel: str) -> str:
    return SAMPLE[fuel].read_bytes().decode("cp1252")


def _rows(fuel: str = "gas", text: str | None = None, areas=SMALL) -> list[list[str]]:
    return list(energy.rows(fuel, io.StringIO(text if text is not None else _text(fuel), newline=""), areas_2021=areas))


def _published(fuel: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(_text(fuel), newline="")))


def _serve_samples(monkeypatch, fetched):
    def download(url, target, **kwargs):
        fetched.append((url, target.name))
        shutil.copy(SAMPLE["electricity" if "elec" in url else "gas"], target)
        return target

    monkeypatch.setattr(energy.http, "download", download)
    monkeypatch.setattr(energy, "AREAS_2021", SMALL)


def test_header_and_columns():
    for fuel in SAMPLE:
        assert energy.HEADER == _published(fuel)[0]
    assert energy.COLUMNS == [
        "fuel", "year", "la_code", "la", "msoa_code", "msoa", "lsoa_code", "lsoa", "meters", "consumption_kwh",
        "mean_consumption_kwh_per_meter", "median_consumption_kwh_per_meter",
    ]
    schema = dict(energy.SCHEMA)
    assert schema["year"] == schema["meters"] == "INT64"
    assert schema["consumption_kwh"] == schema["median_consumption_kwh_per_meter"] == "FLOAT64"
    assert schema["lsoa_code"] == "STRING"


def test_rows_are_long_with_the_fuel_first_and_values_unchanged():
    for fuel in SAMPLE:
        rows = _rows(fuel)
        assert len(rows) == 60
        assert rows == [[fuel, *row] for row in _published(fuel)[1:]]
    welsh = [r for r in _rows("electricity") if r[1] == "2015" and r[6].startswith("W01")][0]
    assert welsh[3] == "Isle of Anglesey / Ynys Môn"


def test_energy_files_found_by_title_not_name(api, monkeypatch, tmp_path):
    for fuel, page in energy.PAGES.items():
        for attachment in api[page]["details"]["attachments"]:
            if attachment["title"].startswith(energy.TITLES[fuel]):
                attachment["filename"] = f"renamed_{fuel}_2010-2025.csv"
                attachment["url"] = f"https://assets.publishing.service.gov.uk/media/new/{attachment['filename']}"
                attachment["title"] = attachment["title"].replace("2010 to 2024", "2010 to 2025")
    fetched = []
    _serve_samples(monkeypatch, fetched)
    client = FakeWarehouse()
    assert energy.load(client, tmp_path) == {"energy_consumption_lsoa": 120}
    assert fetched == [
        ("https://assets.publishing.service.gov.uk/media/new/renamed_electricity_2010-2025.csv", "renamed_electricity_2010-2025.csv"),
        ("https://assets.publishing.service.gov.uk/media/new/renamed_gas_2010-2025.csv", "renamed_gas_2010-2025.csv"),
    ]


def test_load_takes_the_lsoa_file_from_each_page(api, monkeypatch, tmp_path):
    fetched = []
    _serve_samples(monkeypatch, fetched)
    client = FakeWarehouse()
    assert energy.load(client, tmp_path) == {"energy_consumption_lsoa": 120}
    assert [url for url, _ in fetched] == [ELECTRICITY_URL, GAS_URL]
    table = client.tables["energy_consumption_lsoa"]
    assert table == _rows("electricity") + _rows("gas")
    # Windows-1252 bytes 0xF4 and 0xA0 arrive as UTF-8 text.
    assert "Isle of Anglesey / Ynys Môn" in (tmp_path / "energy_consumption_lsoa.csv").read_text(encoding="utf-8")


def test_load_raises_without_an_lsoa_file(api, tmp_path):
    page = api[energy.PAGES["gas"]]
    page["details"]["attachments"] = [a for a in page["details"]["attachments"] if "(LSOA)" not in a["title"]]
    with pytest.raises(LookupError, match="Domestic gas consumption by Lower Layer Super Output Area"):
        energy.load(FakeWarehouse(), tmp_path)


def test_edition_is_the_later_page_update(api):
    assert energy.edition() == "2026-05-05"
    api[energy.PAGES["electricity"]]["public_updated_at"] = "2026-12-17T09:30:00+00:00"
    assert energy.edition() == "2026-12-17"


def test_energy_header_change_raises():
    text = _text("gas").replace("Median_consumption_kWh_per_meter", "Median_consumption_kWh_per_meter_point", 1)
    with pytest.raises(ValueError, match=r"gas.*position 11"):
        _rows("gas", text)
    text = _text("electricity").replace("Year,LA_code", "Year,Number of non-consuming meters,LA_code", 1)
    with pytest.raises(ValueError, match=r"electricity.*position 2"):
        _rows("electricity", text)


def test_unallocated_rows_are_kept_as_published():
    for fuel in SAMPLE:
        unallocated = [r for r in _rows(fuel) if r[6] == "Unallocated"]
        assert len(unallocated) == 15
        assert [r[1] for r in unallocated] == [str(y) for y in range(2010, 2025)]
        assert all(r[2:8] == ["Unallocated"] * 6 for r in unallocated)
    assert [r for r in _rows("gas") if r[6] == "Unallocated"][0][8:] == ["67568", "931766817", "13790.06064", "11659"]


def test_blank_measures_stay_empty():
    blank = [r for r in _rows("gas") if r[8:] == ["", "", "", ""]]
    assert [(r[1], r[6]) for r in blank] == [("2015", "E01012981"), ("2015", "S01015122"), ("2015", "W01000018")]
    blank = [r for r in _rows("electricity") if r[8:] == ["", "", "", ""]]
    assert [(r[1], r[6]) for r in blank] == [("2015", "E01012678"), ("2015", "S01015947")]


def test_years_come_from_the_year_column():
    rows = _rows("electricity")
    assert sorted({int(r[1]) for r in rows}) == list(range(2010, 2025))
    with pytest.raises(ValueError, match=r"'2O24' is not a year"):
        _rows("gas", _text("gas").replace("2024,E06", "2O24,E06", 1))


def test_a_gap_in_the_years_raises():
    text = "".join(line for line in _text("gas").splitlines(keepends=True) if not line.startswith("2017,"))
    with pytest.raises(ValueError, match="gap in the years between 2016 and 2018"):
        _rows("gas", text)


def test_years_from_2015_must_hold_the_2021_neighbourhoods():
    assert energy.AREAS_2021 == {"E01": 33_755, "W01": 1_917}
    with pytest.raises(ValueError, match=r"gas 2015.*E01: 1 distinct codes, expected 2"):
        _rows("gas", areas={"E01": 2, "W01": 1})
    # 2010 to 2014 are on the 2011 set, so they are not held to the 2021 counts.
    lines = _text("gas").splitlines(keepends=True)
    without_welsh_2010 = "".join(line for line in lines if not (line.startswith("2010,W06")))
    assert len(_rows("gas", without_welsh_2010)) == 59
    without_welsh_2015 = "".join(line for line in lines if not (line.startswith("2015,W06")))
    with pytest.raises(ValueError, match=r"gas 2015.*W01: 0 distinct codes, expected 1"):
        _rows("gas", without_welsh_2015)


def test_an_unexpected_area_prefix_raises():
    with pytest.raises(ValueError, match="N01"):
        _rows("gas", _text("gas").replace(",S01007467,", ",N01007467,", 1))


def test_repeated_neighbourhood_in_a_year_raises():
    lines = _text("gas").splitlines(keepends=True)
    with pytest.raises(ValueError, match=r"repeated .*2010.*E01011954"):
        _rows("gas", "".join(lines[:2] + lines[1:]))


def test_a_measure_that_is_not_a_number_raises():
    with pytest.raises(ValueError, match=r"Consumption_kWh: '3,061,223.7' is not a plain number"):
        _rows("electricity", _text("electricity").replace(",962,3061223.7,", ',962,"3,061,223.7",', 1))
    with pytest.raises(ValueError, match=r"Meters '953.5'"):
        _rows("gas", _text("gas").replace(",953,", ",953.5,", 1))
