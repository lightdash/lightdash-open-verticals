import copy
import json
import shutil
from pathlib import Path

import pytest

from loaders import sheets
from loaders.sources import dft_connectivity as conn, govuk
from tests.loaders import ods
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "transport"
# The LSOA sheet of the real 2025 workbook: its two title rows, the header and the first 6 English and first 4
# Welsh neighbourhoods, values as published.
SAMPLE = SAMPLES / "connectivity_metrics_2025_sample.ods"
PAGE_JSON = SAMPLES / "connectivity_page.json"  # the content API response for the publication page, trimmed
FILE_URL = "https://assets.publishing.service.gov.uk/media/68c966fc07d9e92bc5517b80/connectivity_metrics_2025.ods"
SMALL = {"E01": 6, "W01": 4}


@pytest.fixture
def api(monkeypatch):
    page = json.loads(PAGE_JSON.read_text())

    def fake(url, **kwargs):
        assert url == govuk.API + conn.PAGE
        return copy.deepcopy(page)

    monkeypatch.setattr(govuk.http, "get_json", fake)
    return page


def _sheet():
    return [list(r) for r in sheets.read_sheet(SAMPLE, conn.SHEET)]


def _spoilt(tmp_path, change) -> Path:
    book = ods.read_all(SAMPLE)
    change(book["LSOA"])
    return ods.write(tmp_path / "spoilt.ods", book)


def test_every_header_is_mapped():
    published = [sheets.clean(c) for c in _sheet()[2]]
    assert published[0] == "LSOA21CD"
    assert list(conn.HEADERS) == published[1:]
    assert len(conn.HEADERS) == 35
    assert len(set(conn.HEADERS.values())) == 35
    assert {p for p, _ in conn.HEADERS.values()} == {
        "employment", "education", "healthcare", "leisure_and_community", "shopping", "residential", "overall",
    }
    assert {m for _, m in conn.HEADERS.values()} == {"walking", "cycling", "public_transport", "driving", "overall"}
    assert conn.HEADERS["Overall"] == ("overall", "overall")
    assert conn.HEADERS["Leisure and Community (walking)"] == ("leisure_and_community", "walking")
    assert conn.HEADERS["Overall (driving)"] == ("overall", "driving")
    assert conn.HEADERS["Healthcare (overall)"] == ("healthcare", "overall")


def test_business_maps_to_employment():
    assert conn.HEADERS["Business (public transport)"] == ("employment", "public_transport")
    assert "Employment (public transport)" not in conn.HEADERS


def test_rows_are_long_one_per_area_purpose_and_mode_with_scores_as_published():
    rows = conn.read(SAMPLE, areas=SMALL)
    assert conn.COLUMNS == ["lsoa_code", "purpose", "mode", "score"]
    assert dict(conn.SCHEMA) == {"lsoa_code": "STRING", "purpose": "STRING", "mode": "STRING", "score": "FLOAT64"}
    assert len(rows) == 10 * 35
    assert rows[0] == ["E01000001", "employment", "walking", "99.03"]
    assert rows[1] == ["E01000001", "education", "walking", "76.71"]
    business = [r for r in rows if r[0] == "E01000001" and r[2] == "public_transport" and r[1] == "employment"]
    assert len(business) == 1
    sheet = _sheet()
    assert business[0][3] == sheets.clean(sheet[3][15])
    assert rows[349] == ["W01000006", "overall", "overall", sheets.clean(sheet[12][35])]


def test_an_unknown_header_raises(tmp_path):
    def rename(rows):
        rows[2][15] = "Employment (public transport)"

    with pytest.raises(ValueError, match=r"LSOA: expected 'Business \(public transport\)' at P3"):
        conn.read(_spoilt(tmp_path, rename), areas=SMALL)

    def extra(rows):
        for row in rows:
            row.append("Decile" if row is rows[2] else "")

    with pytest.raises(ValueError, match=r"LSOA: expected '' at AK3, found 'Decile'"):
        conn.read(_spoilt(tmp_path, extra), areas=SMALL)


def test_35672_areas_required(tmp_path):
    assert conn.AREAS == {"E01": 33_755, "W01": 1_917}
    assert sum(conn.AREAS.values()) == 35_672
    with pytest.raises(ValueError, match=r"E01: 6 distinct codes, expected 33755"):
        conn.read(SAMPLE)

    def drop_welsh(rows):
        del rows[-1]

    with pytest.raises(ValueError, match=r"W01: 3 distinct codes, expected 4"):
        conn.read(_spoilt(tmp_path, drop_welsh), areas=SMALL)


def test_a_repeated_neighbourhood_raises(tmp_path):
    def repeat(rows):
        rows.append(list(rows[3]))

    with pytest.raises(ValueError, match=r"repeated neighbourhood code E01000001"):
        conn.read(_spoilt(tmp_path, repeat), areas=SMALL)


def test_a_score_that_is_not_a_number_raises(tmp_path):
    def text(rows):
        rows[5][3] = "n/a"

    with pytest.raises(ValueError, match=r"LSOA D6 \(E01000003\): Healthcare \(walking\): 'n/a' is not a plain number"):
        conn.read(_spoilt(tmp_path, text), areas=SMALL)


def test_edition_is_the_file_title_and_the_page_update(api):
    assert conn.edition() == "Connectivity metrics 2025, 2025-09-29"


def test_load_takes_the_workbook_from_the_page(api, monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append((url, target.name))
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(conn.http, "download", download)
    monkeypatch.setattr(conn, "AREAS", SMALL)
    client = FakeWarehouse()
    assert conn.load(client, tmp_path) == {"transport_connectivity": 350}
    assert fetched == [(FILE_URL, "connectivity_metrics_2025.ods")]
    assert client.tables["transport_connectivity"] == conn.read(SAMPLE, areas=SMALL)
