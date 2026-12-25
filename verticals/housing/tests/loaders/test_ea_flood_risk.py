import csv
import io
import json
import zipfile
from pathlib import Path

import pytest

from loaders.sources import ea_flood_risk as flood
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "flood"
# A cut-down of the real properties file (UTF-8 with BOM, CRLF, as published in the zip of 3 November 2026): the
# header and the first row of each property type, risk band and with or without a UPRN, 20 rows.
CSV = SAMPLES / "RoFRS_PropertiesAtRisk.csv"
# The data.gov.uk catalogue record for the dataset, cut down to its resources and three extras.
RECORD = json.loads((SAMPLES / "catalogue_record.json").read_text())
FILE_URL = ("https://environment.data.gov.uk/api/file/download?fileDataSetId=9bd263eb-a5ce-46b6-b217-dc93d8699ef3"
            "&fileName=RoFRS_Properties_in_Areas_at_Risk.zip")
MEMBER = "RoFRS_Properties_in_Areas_at_Risk/DATA/RoFRS_PropertiesAtRisk.csv"


def _text(text: str | None = None) -> io.StringIO:
    return io.StringIO(text if text is not None else CSV.read_bytes().decode("utf-8-sig"), newline="")


def _rows(text: str | None = None) -> list[list[str]]:
    return list(flood.rows(_text(text), minimum=1))


def _published() -> list[list[str]]:
    return list(csv.reader(_text()))


@pytest.fixture
def served(monkeypatch):
    """Serve the catalogue record and a zip of the fixture; returns the URLs asked for and the zip members."""
    asked: list[str] = []
    # Member dates as in the live zip: folder 23 September, CSV 13 October, product description 3 November 2026.
    members: dict[str, tuple[tuple, bytes]] = {
        "RoFRS_Properties_in_Areas_at_Risk/": ((2026, 9, 23, 10, 5, 0), b""),
        MEMBER: ((2026, 10, 13, 11, 4, 0), CSV.read_bytes()),
        "RoFRS_Properties_in_Areas_at_Risk/SUPPORTING_DOCUMENTS/RoFRS Product Description.pdf":
            ((2026, 11, 3, 11, 47, 0), b"%PDF"),
    }

    def get_json(url, *, pause=0.0):
        asked.append(url)
        return RECORD

    def download(url, target, **kwargs):
        asked.append(url)
        with zipfile.ZipFile(target, "w") as archive:
            for name, (when, data) in members.items():
                archive.writestr(zipfile.ZipInfo(name, date_time=when), data)
        return target

    monkeypatch.setattr(flood.http, "get_json", get_json)
    monkeypatch.setattr(flood.http, "download", download)
    monkeypatch.setattr(flood, "MINIMUM_ROWS", 1)
    flood.forget_downloads()
    yield asked, members
    flood.forget_downloads()


def test_file_url_comes_from_the_catalogue(served, tmp_path):
    asked, _ = served
    assert flood.file_url(RECORD["result"]) == FILE_URL
    client = FakeWarehouse()
    assert flood.load(client, tmp_path) == {"flood_risk_properties": 20}
    assert asked == [flood.CATALOGUE, FILE_URL]
    assert flood.CATALOGUE == ("https://ckan.publishing.service.gov.uk/api/action/package_show"
                               "?id=risk-of-flooding-from-rivers-and-sea-properties-in-areas-at-risk2")
    assert not (tmp_path / "flood.zip").exists()
    # No resource of that name, or two, raises.
    renamed = {**RECORD["result"], "resources": [{**RECORD["result"]["resources"][0], "name": "Other.zip"}]}
    with pytest.raises(LookupError, match="RoFRS_Properties_in_Areas_at_Risk.zip"):
        flood.file_url(renamed)


def test_edition_is_the_newest_member_date_in_the_zip(served, tmp_path):
    asked, members = served
    # The catalogue's revision date (2026-06-18) is not used: it stayed put when the file was replaced.
    assert flood.edition() == "2026-11-03"
    del members["RoFRS_Properties_in_Areas_at_Risk/SUPPORTING_DOCUMENTS/RoFRS Product Description.pdf"]
    flood.forget_downloads()
    assert flood.edition() == "2026-10-13"


def test_a_run_downloads_the_zip_once(served, tmp_path):
    asked, _ = served
    flood.edition()
    assert flood.load(FakeWarehouse(), tmp_path) == {"flood_risk_properties": 20}
    assert asked.count(FILE_URL) == 1
    # Once loaded, the zip is gone and a later run downloads afresh.
    flood.edition()
    assert asked.count(FILE_URL) == 2


def test_header_is_upper_case_as_published():
    assert _published()[0] == ["UPRN", "TOPO_TOID", "PROPERTY_TYPE", "RISK_BAND"] == flood.HEADER
    text = CSV.read_bytes().decode("utf-8-sig").replace("PROPERTY_TYPE,RISK_BAND", "Property_Type,Risk_Band", 1)
    with pytest.raises(ValueError, match=r"properties at risk: header differs at position 3: found 'Property_Type'"):
        _rows(text)


def test_the_confidence_column_is_no_longer_expected():
    # The file carried an empty fifth column, CONFIDENCE, until the zip of 30 November 2026.
    text = CSV.read_bytes().decode("utf-8-sig").replace("RISK_BAND\r\n", "RISK_BAND,CONFIDENCE\r\n", 1)
    with pytest.raises(ValueError, match=r"header differs at position 5: found 'CONFIDENCE', expected ''"):
        _rows(text)


def test_rows_keep_uprn_type_and_band():
    published = _published()[1:]
    assert _rows() == [[r[0], r[2], r[3]] for r in published]
    assert flood.COLUMNS == ["uprn", "property_type", "risk_band"]


def test_band_values_are_the_four_known():
    assert {r[2] for r in _rows()} == set(flood.BANDS) == {"Very low", "Low", "Medium", "High"}
    text = CSV.read_bytes().decode("utf-8-sig").replace(",RES,High\r\n", ",RES,Very high\r\n", 1)
    with pytest.raises(ValueError, match=r"properties at risk line 3: new risk band 'Very high'"):
        _rows(text)


def test_rows_without_a_uprn_are_kept():
    rows = _rows()
    assert sum(1 for r in rows if r[0] == "") == 12
    assert ["", "RES", "Low"] in rows
    text = CSV.read_bytes().decode("utf-8-sig").replace("100050089000,", "1000500890O0,", 1)
    with pytest.raises(ValueError, match=r"properties at risk line 2: UPRN '1000500890O0' is not digits"):
        _rows(text)


def test_property_types_are_the_three_known():
    assert {r[1] for r in _rows()} == set(flood.PROPERTY_TYPES) == {"RES", "NRP", "UNC"}
    text = CSV.read_bytes().decode("utf-8-sig").replace(",UNC,High\r\n", ",MIX,High\r\n", 1)
    with pytest.raises(ValueError, match=r"properties at risk line 18: new property type 'MIX'"):
        _rows(text)


def test_a_short_file_raises():
    with pytest.raises(ValueError, match=r"only 20 rows, expected at least 2000000"):
        list(flood.rows(_text()))


def test_the_zip_must_hold_one_properties_file(served, tmp_path):
    _, members = served
    del members[MEMBER]
    with pytest.raises(LookupError, match="expected one RoFRS_PropertiesAtRisk.csv in the zip, found 0"):
        flood.load(FakeWarehouse(), tmp_path)
