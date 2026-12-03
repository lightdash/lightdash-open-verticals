import copy
import csv
import io
import json
import shutil
from pathlib import Path

import pytest

from loaders.sources import english_deprivation as eng, govuk
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "deprivation"
SAMPLE = SAMPLES / "File_7_IoD2025_sample.csv"  # the real File 7 header and its first 20 rows (CRLF, as published)
PAGE = "government/statistics/english-indices-of-deprivation-2025"
SMALL = {"E01": 20}


def _text() -> str:
    return SAMPLE.read_bytes().decode("utf-8")


def _rows(text: str | None = None, areas=SMALL) -> list[list[str]]:
    return list(eng.rows(io.StringIO(text if text is not None else _text(), newline=""), areas=areas))


@pytest.fixture
def api(monkeypatch):
    served = {
        eng.COLLECTION: json.loads((SAMPLES / "iod_collection.json").read_text()),
        PAGE: json.loads((SAMPLES / "iod_2025_page.json").read_text()),
    }

    def fake(url, **kwargs):
        return copy.deepcopy(served[url.removeprefix(govuk.API)])

    monkeypatch.setattr(govuk.http, "get_json", fake)
    return served


def test_header_is_the_published_one_with_column_37_cut_short():
    published = next(csv.reader(io.StringIO(_text(), newline="")))
    assert eng.HEADER == published
    assert len(eng.HEADER) == 56
    assert eng.HEADER[36] == "Children and Young People Sub-domain Decile (where 1 is most deprived 10% of LSO"


def test_the_cut_short_header_passes_and_rows_load_unchanged():
    rows = _rows()
    assert len(rows) == 20
    assert rows[0][:7] == ["E01000001", "City of London 001A", "E09000001", "City of London", "8.742", "26525", "8"]
    assert rows[0][-4:] == ["1795", "149", "520", "1248"]
    assert all(len(r) == 56 for r in rows)


def test_a_corrected_header_raises():
    text = _text().replace("most deprived 10% of LSO,", "most deprived 10% of LSOAs),", 1)
    assert text != _text()
    with pytest.raises(ValueError, match=r"File 7.*position 37"):
        _rows(text)


def test_columns_are_raw_names_and_typed():
    assert eng.COLUMNS[:4] == ["lsoa_code_2021", "lsoa_name_2021", "local_authority_district_code_2024", "local_authority_district_name_2024"]
    assert eng.COLUMNS[4] == "index_of_multiple_deprivation_imd_score"
    assert len(set(eng.COLUMNS)) == 56
    schema = dict(eng.SCHEMA)
    assert [schema[c] for c in eng.COLUMNS[:4]] == ["STRING"] * 4
    assert schema["index_of_multiple_deprivation_imd_score"] == "FLOAT64"
    assert schema["index_of_multiple_deprivation_imd_rank_where_1_is_most_deprived"] == "INT64"
    assert schema["total_population_mid_2022"] == "INT64"


def test_33755_english_neighbourhoods_are_required():
    assert eng.AREAS == {"E01": 33_755}
    with pytest.raises(ValueError, match=r"E01: 20 distinct codes, expected 33755"):
        _rows(areas=eng.AREAS)


def test_a_welsh_or_old_code_raises():
    text = _text().replace("E01000001,City", "W01000001,City", 1)
    with pytest.raises(ValueError, match="unexpected prefix W01"):
        _rows(text)


def test_a_rank_that_is_not_a_whole_number_raises():
    text = _text().replace("8.742,26525,8,", "8.742,26525.5,8,", 1)
    with pytest.raises(ValueError, match=r"26525.5"):
        _rows(text)


def test_a_blank_measure_raises():
    text = _text().replace("8.742,26525,8,", "8.742,,8,", 1)
    with pytest.raises(ValueError, match="Rank"):
        _rows(text)


def test_a_short_row_raises():
    lines = _text().splitlines(keepends=True)
    lines[3] = lines[3].rstrip("\r\n").rsplit(",", 1)[0] + "\r\n"
    with pytest.raises(ValueError, match="55 cells"):
        _rows("".join(lines))


def test_newest_release_is_the_highest_year_page_with_exactly_that_title(api):
    assert eng.newest_release() == (PAGE, 2025)
    docs = api[eng.COLLECTION]["links"]["documents"]
    docs.insert(0, docs.pop(next(i for i, d in enumerate(docs) if d["title"] == "English indices of deprivation 2019")))
    assert eng.newest_release() == (PAGE, 2025)


def test_newest_release_raises_when_no_page_has_the_title(api):
    for d in api[eng.COLLECTION]["links"]["documents"]:
        d["title"] = d["title"].replace("English indices", "Indices")
    with pytest.raises(LookupError, match="English indices of deprivation YYYY"):
        eng.newest_release()


def test_edition_is_the_title_year_and_the_page_update_date(api):
    assert eng.edition() == "2025, 2025-11-17"


def test_load_finds_file_7_by_title_and_replaces_the_table(api, monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append(url)
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(eng.http, "download", download)
    monkeypatch.setattr(eng, "AREAS", SMALL)
    client = FakeWarehouse()
    assert eng.load(client, tmp_path) == {"english_deprivation": 20}
    assert fetched == ["https://assets.publishing.service.gov.uk/media/691ded56d140bbbaa59a2a7d/File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv"]
    assert client.tables["english_deprivation"][0][:2] == ["E01000001", "City of London 001A"]


def test_load_raises_without_a_file_7(api, monkeypatch, tmp_path):
    attachments = api[PAGE]["details"]["attachments"]
    api[PAGE]["details"]["attachments"] = [a for a in attachments if not a["title"].startswith("File 7:")]
    with pytest.raises(LookupError, match="File 7:"):
        eng.load(FakeWarehouse(), tmp_path)
