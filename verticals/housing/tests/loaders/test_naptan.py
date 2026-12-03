import csv
import io
import shutil
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import naptan
from tests.loaders.fakes import FakeWarehouse

# The real header and 36 real rows of the national CSV (UTF-8, LF, as published on 28 November 2026): the first
# 8 rows, the first row of every other stop type, the 3 rows with a 0 easting and northing, one with easting 7 and
# northing 0, the two with a space before the easting or northing, active rows with no longitude and latitude,
# the one pending row, a row with no modification time and a quoted locality name.
SAMPLE = Path(__file__).resolve().parents[1] / "fixtures" / "transport" / "naptan_stops_sample.csv"
SMALL = 30


def _text() -> str:
    return SAMPLE.read_text(encoding="utf-8")


def _rows(text: str | None = None, minimum: int = SMALL) -> list[list[str]]:
    return list(naptan.rows(io.StringIO(text if text is not None else _text(), newline=""), minimum=minimum))


def _by_code(rows=None) -> dict[str, dict[str, str]]:
    return {r[0]: dict(zip(naptan.COLUMNS, r)) for r in (rows if rows is not None else _rows())}


def _published() -> list[list[str]]:
    return list(csv.reader(io.StringIO(_text(), newline="")))


def test_columns_and_schema():
    assert naptan.HEADER == _published()[0]
    assert len(naptan.HEADER) == 43
    assert naptan.COLUMNS == [
        "atco_code", "common_name", "locality_name", "easting", "northing", "longitude", "latitude", "stop_type",
        "bus_stop_type", "administrative_area_code", "modification_datetime", "status",
    ]
    schema = dict(naptan.SCHEMA)
    assert schema["easting"] == schema["northing"] == "INT64"
    assert schema["longitude"] == schema["latitude"] == "FLOAT64"
    assert schema["modification_datetime"] == schema["atco_code"] == schema["administrative_area_code"] == "STRING"


def test_every_row_is_loaded_with_values_as_published():
    rows = _rows()
    assert len(rows) == 36
    assert rows[0] == [
        "0100BRP90311", "Temple Meads Stn", "Temple Meads", "359403", "172513", "-2.5856", "51.45014", "BCT", "MKD",
        "009", "2019-09-13T10:41:38", "active",
    ]
    statuses = [r[-1] for r in rows]
    assert statuses.count("inactive") == 5 and statuses.count("pending") == 1
    assert _by_code()["0180BAC49604"]["locality_name"] == '"Western Riverside "'
    assert _by_code()["0500HSTNS134"]["modification_datetime"] == ""


def test_header_change_raises():
    text = _text().replace(",Longitude,Latitude,", ",Latitude,Longitude,", 1)
    with pytest.raises(ValueError, match=r"NaPTAN stops: header differs at position 30: found 'Latitude'"):
        _rows(text)
    text = _text().replace(",Status\n", ",Status,Notes2\n", 1)
    with pytest.raises(ValueError, match=r"position 44: found 'Notes2', expected ''"):
        _rows(text)


def test_atco_code_is_unique():
    lines = _text().splitlines(keepends=True)
    with pytest.raises(ValueError, match=r"repeated ATCOCode 010000056"):
        _rows("".join(lines[:3] + lines[2:]))


def test_blank_longitude_rows_are_kept():
    found = _by_code()
    for code in ("0500HABBR004", "0500HABBR003", "0500HSTNS134", "6160206", "61602155"):
        assert found[code]["longitude"] == found[code]["latitude"] == ""
        assert found[code]["easting"] and found[code]["northing"]
        assert found[code]["status"] == "active"


def test_zero_grid_reference_is_empty():
    found = _by_code()
    for code in ("260000T11", "260002504", "260011140"):
        assert found[code]["easting"] == found[code]["northing"] == ""
        # The published longitude and latitude are kept as they are.
        assert found[code]["longitude"] == "-7.557259"
    # A northing of 0 with an easting of 7 is the same placeholder (the grid's false origin), so it is emptied too.
    assert found["260000711"]["easting"] == found["260000711"]["northing"] == ""
    assert sum(1 for r in found.values() if r["easting"] == "") == 4


def test_a_space_before_a_grid_reference_is_dropped():
    found = _by_code()
    assert (found["6160206"]["easting"], found["6160206"]["northing"]) == ("279232", "654873")
    assert (found["61602155"]["easting"], found["61602155"]["northing"]) == ("282423", "662603")


def test_a_grid_reference_that_is_not_a_whole_number_raises():
    with pytest.raises(ValueError, match=r"NaPTAN stops line 2 \(0100BRP90311\): Easting '359403.5'"):
        _rows(_text().replace(",359403,", ",359403.5,", 1))
    with pytest.raises(ValueError, match=r"Longitude: 'west' is not a plain number"):
        _rows(_text().replace(",-2.5856,", ",west,", 1))


def test_a_file_under_300000_rows_raises():
    assert naptan.MINIMUM_ROWS == 300_000
    with pytest.raises(ValueError, match=r"only 36 rows, expected at least 300000"):
        _rows(minimum=naptan.MINIMUM_ROWS)
    assert len(_rows(minimum=36)) == 36
    with pytest.raises(ValueError, match=r"only 36 rows, expected at least 37"):
        _rows(minimum=37)


def test_a_row_of_the_wrong_width_raises():
    with pytest.raises(ValueError, match=r"line 2: 42 cells, the header has 43"):
        _rows(_text().replace(",active\n", "\n", 1))


def test_edition_is_todays_date(monkeypatch):
    monkeypatch.setattr(naptan, "_today", lambda: date(2026, 11, 28))
    assert naptan.edition() == "2026-11-28"


def test_load_fetches_the_api_file(monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append((url, target.name))
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(naptan.http, "download", download)
    monkeypatch.setattr(naptan, "MINIMUM_ROWS", SMALL)
    client = FakeWarehouse()
    assert naptan.load(client, tmp_path) == {"naptan_stops": 36}
    assert fetched == [("https://naptan.api.dft.gov.uk/v1/access-nodes?dataFormat=csv", "Stops.csv")]
    assert client.tables["naptan_stops"] == _rows()


def test_a_stop_type_outside_the_schema_guide_raises():
    # A defined code that the file does not use today still loads; anything else stops the load before the table is
    # replaced, so last week's table is kept.
    assert len(naptan.STOP_TYPES) == 23
    assert {"BCP", "SDA", "LCE", "LCB", "LPL"} <= naptan.STOP_TYPES
    assert _by_code(_rows(_text().replace(",BCT,MKD,", ",BCP,,", 1)))["0100BRP90311"]["stop_type"] == "BCP"
    with pytest.raises(ValueError, match=r"NaPTAN stops line 2 \(0100BRP90311\): StopType 'XYZ' is not a code"):
        _rows(_text().replace(",BCT,MKD,", ",XYZ,MKD,", 1))
    with pytest.raises(ValueError, match=r"StopType '' is not a code"):
        _rows(_text().replace(",BCT,MKD,", ",,MKD,", 1))


def test_a_bad_stop_type_keeps_the_last_table(monkeypatch, tmp_path):
    def download(url, target, **kwargs):
        target.write_text(_text().replace(",BCT,MKD,", ",XYZ,MKD,", 1), encoding="utf-8")
        return target

    monkeypatch.setattr(naptan.http, "download", download)
    monkeypatch.setattr(naptan, "MINIMUM_ROWS", SMALL)
    client = FakeWarehouse()
    with pytest.raises(ValueError, match="StopType 'XYZ'"):
        naptan.load(client, tmp_path)
    assert "naptan_stops" not in client.tables


def test_staging_accepts_every_defined_stop_type():
    import yaml

    staging = yaml.safe_load((Path(__file__).resolve().parents[2] / "dbt/models/staging/_staging.yml").read_text())
    model = next(m for m in staging["models"] if m["name"] == "stg_naptan_stops")
    column = next(c for c in model["columns"] if c["name"] == "stop_type")
    accepted = next(t["accepted_values"] for t in column["data_tests"] if isinstance(t, dict) and "accepted_values" in t)
    assert set(accepted["arguments"]["values"]) == naptan.STOP_TYPES
