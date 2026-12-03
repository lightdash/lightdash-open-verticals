import csv
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from loaders.sources import onsud
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "onsud"
# Cut-downs of the eleven regional files in the September 2026 (Epoch 128) zip (UTF-8 with BOM, CRLF, as
# published): the header and the first two rows of each, plus, for Wales, the first row with a decimal grid
# reference and the first row with no postcode.
REGIONS = ("EE", "EM", "LN", "NE", "NW", "SC", "SE", "SW", "WA", "WM", "YH")
MEMBERS = {f"Data/ONSUD_E128_SEP_2026_{r}.csv": SAMPLES / f"ONSUD_E128_SEP_2026_{r}.csv" for r in REGIONS}
WALES = MEMBERS["Data/ONSUD_E128_SEP_2026_WA.csv"]
SCOTLAND = MEMBERS["Data/ONSUD_E128_SEP_2026_SC.csv"]


def _item(title, item_id, kind="CSV Collection"):
    return {"id": item_id, "title": title, "type": kind}


def _published(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.reader(handle))


def _zip(path: Path, members: dict[str, Path | bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("Data/", "")
        for name, source in members.items():
            archive.writestr(name, source.read_bytes() if isinstance(source, Path) else source)
        archive.writestr("Documents/LSOA21 LSOA (2021) names and codes EW as at 12_21.csv", "ignored")
        archive.writestr("User Guide/ONSUD User Guide Sep 2026.pdf", "ignored")
    return path


@pytest.fixture
def archive(monkeypatch):
    """Serve a zip of the fixtures as the newest edition; returns the members dict to edit before `load`."""
    members: dict[str, Path | bytes] = dict(MEMBERS)
    fetched, checked = [], []

    def download(url, target, **kwargs):
        fetched.append(url)
        return _zip(target, members)

    monkeypatch.setattr(onsud, "latest_item", lambda: ("4198f5e0d6654d8a9661d0c15d4f912b", "September 2026 (Epoch 128)"))
    monkeypatch.setattr(onsud.http, "download", download)
    monkeypatch.setattr(onsud, "check_neighbourhoods", lambda codes: checked.append(sorted(codes)))
    return members, fetched, checked


def test_newest_epoch_wins():
    results = [
        _item("ONS UPRN Directory (December 2025) (Epoch 123)", "cf1e4c08e78d48e387bcfab837f4e1d0"),
        _item("ONS UPRN Directory (September 2026) (Epoch 128)", "4198f5e0d6654d8a9661d0c15d4f912b"),
        _item("ONS UPRN Directory (November 2025) (Epoch 122)", "3ceb08e2100947409b0cb9d5ab5baf00"),
    ]
    assert onsud.pick_latest(results) == ("4198f5e0d6654d8a9661d0c15d4f912b", "September 2026 (Epoch 128)")


def test_user_guide_items_are_ignored():
    results = [
        _item("ONS UPRN Directory (September 2026) (Epoch 128) User Guide", "be9d01d5afd7444c90a4dff39088df15"),
        _item("ONS UPRN Directory (December 2025) (Epoch 123)", "cf1e4c08e78d48e387bcfab837f4e1d0"),
        _item("ONS UPRN Directory (January 2017) User Guide", "be2775f7758c43208e32a2f705df1097", kind="PDF"),
    ]
    assert onsud.pick_latest(results) == ("cf1e4c08e78d48e387bcfab837f4e1d0", "December 2025 (Epoch 123)")
    with pytest.raises(LookupError, match="no ONS UPRN Directory download found"):
        onsud.pick_latest(results[:1])


def test_titles_without_an_epoch_still_parse():
    old = [_item("ONS UPRN Directory (February 2023)", "2ae3902e2ab44a9e81329c4705d347d1"),
           _item("ONS UPRN Directory (January 2017)", "cd4c561dbddb4e728518f6a04cbab2fb")]
    assert onsud.pick_latest(old) == ("2ae3902e2ab44a9e81329c4705d347d1", "February 2023")
    newer = old + [_item("ONS UPRN Directory (October 2024) (Epoch 113)", "4d3c902b039a4816b460bb667e18bde6")]
    assert onsud.pick_latest(newer) == ("4d3c902b039a4816b460bb667e18bde6", "October 2024 (Epoch 113)")


def test_search_asks_the_portal_for_onsud_items_by_ons(monkeypatch):
    asked = []

    def get_json(url, *, pause=0.0):
        asked.append((url, pause))
        return {"results": [_item("ONS UPRN Directory (September 2026) (Epoch 128)", "4198f5e0d6654d8a9661d0c15d4f912b")]}

    monkeypatch.setattr(onsud.http, "get_json", get_json)
    assert onsud.edition() == "September 2026 (Epoch 128)"
    (url, pause), = asked
    assert url.startswith(onsud.nspl.SEARCH_URL + "?") and pause == 3
    assert parse_qs(urlparse(url).query)["q"] == ['title:"ONS UPRN Directory" AND owner:ONSGeography_data']


def test_scotland_file_is_skipped(archive, tmp_path):
    members, fetched, checked = archive
    members["Data/ONSUD_E128_SEP_2026_SC.csv"] = b"not a csv the loader could read"
    client = FakeWarehouse()
    # Ten regional files of two rows each, plus Wales's two extra rows.
    assert onsud.load(client, tmp_path) == {"onsud": 22}
    assert fetched == [onsud.nspl.DOWNLOAD_URL.format(item_id="4198f5e0d6654d8a9661d0c15d4f912b")]
    rows = client.tables["onsud"]
    assert {r[5][:3] for r in rows} == {"E01", "W01"}
    assert not any(r[5].startswith("S") for r in rows)
    assert checked == [sorted({r[5] for r in rows})]
    assert not (tmp_path / "onsud.zip").exists()


def test_rows_keep_eight_columns_in_order(archive, tmp_path):
    client = FakeWarehouse()
    onsud.load(client, tmp_path)
    assert onsud.COLUMNS == ["uprn", "gridgb1e", "gridgb1n", "pcds", "oacd", "lsoacd", "msoacd", "ladcd"]
    published = _published(WALES)
    header = published[0]
    want = [[row[header.index(c)] for c in ("UPRN", "GRIDGB1E", "GRIDGB1N", "PCDS", "OA21CD", "LSOA21CD",
                                             "MSOA21CD", "LAD26CD")] for row in published[1:]]
    welsh = [r for r in client.tables["onsud"] if r[5].startswith("W01")]
    assert welsh == want
    # A decimal grid reference and an empty postcode are kept as published.
    assert ["43042400", "320615.71", "201146.74"] == welsh[2][:3]
    assert welsh[3][0] == "43068503" and welsh[3][3] == ""


def test_census_columns_must_still_be_2021(archive, tmp_path):
    members, _, _ = archive
    members["Data/ONSUD_E128_SEP_2026_NE.csv"] = MEMBERS["Data/ONSUD_E128_SEP_2026_NE.csv"].read_bytes().replace(
        b"LSOA21CD", b"LSOA31CD", 1)
    with pytest.raises(ValueError, match=r"ONSUD_E128_SEP_2026_NE.csv no longer has census columns \['lsoa21cd'\]"):
        onsud.load(FakeWarehouse(), tmp_path)


def test_a_moved_column_raises_naming_the_file(archive, tmp_path):
    members, _, _ = archive
    members["Data/ONSUD_E128_SEP_2026_LN.csv"] = MEMBERS["Data/ONSUD_E128_SEP_2026_LN.csv"].read_bytes().replace(
        b"GRIDGB1E,GRIDGB1N", b"GRIDGB1N,GRIDGB1E", 1)
    with pytest.raises(ValueError, match=r"ONSUD_E128_SEP_2026_LN.csv: header differs at position 2: found 'gridgb1n'"):
        onsud.load(FakeWarehouse(), tmp_path)


def test_new_boundary_years_still_load(archive, tmp_path):
    members, _, _ = archive
    members["Data/ONSUD_E128_SEP_2026_NE.csv"] = MEMBERS["Data/ONSUD_E128_SEP_2026_NE.csv"].read_bytes().replace(
        b"LAD26CD,WD26CD", b"LAD27CD,WD27CD", 1)
    assert onsud.load(FakeWarehouse(), tmp_path) == {"onsud": 22}


def test_ten_regional_files_required(archive, tmp_path):
    members, _, _ = archive
    del members["Data/ONSUD_E128_SEP_2026_YH.csv"]
    with pytest.raises(LookupError, match=r"ONSUD zip is missing regional files \['YH'\]"):
        onsud.load(FakeWarehouse(), tmp_path)
    members["Data/ONSUD_E128_SEP_2026_YH.csv"] = MEMBERS["Data/ONSUD_E128_SEP_2026_YH.csv"]
    members["Data/ONSUD_E128_SEP_2026_NI.csv"] = MEMBERS["Data/ONSUD_E128_SEP_2026_YH.csv"]
    with pytest.raises(LookupError, match=r"unexpected regional file 'Data/ONSUD_E128_SEP_2026_NI.csv'"):
        onsud.load(FakeWarehouse(), tmp_path)


def test_pseudo_codes_are_kept_as_published(archive, tmp_path):
    # In the September 2026 edition none of the eight kept columns holds a pseudo code in England or Wales
    # (checked across all 37,710,416 rows); the pseudo codes are in the dropped columns. Rows carrying them
    # (every Welsh row has region W99999999, these have county and county division W99999999 and no
    # built-up area W45999999) are loaded whole, and nothing in the kept columns is rewritten.
    client = FakeWarehouse()
    onsud.load(client, tmp_path)
    published = _published(WALES)
    header = published[0]
    assert all(row[header.index("RGN26CD")] == "W99999999" for row in published[1:])
    assert all(row[header.index("BUA24CD")] == "W45999999" for row in published[1:])
    welsh = [r for r in client.tables["onsud"] if r[5].startswith("W01")]
    assert [r[0] for r in welsh] == [row[0] for row in published[1:]]


def test_neighbourhoods_must_be_the_2021_set():
    lsoas = {row[18] for path in MEMBERS.values() for row in _published(path)[1:]}
    with pytest.raises(ValueError, match=r"ONSUD neighbourhoods: 1 codes with unexpected prefix S01"):
        onsud.check_neighbourhoods(lsoas)
    with pytest.raises(ValueError, match=r"ONSUD neighbourhoods: E01: 14 distinct codes, expected 33755"):
        onsud.check_neighbourhoods({c for c in lsoas if not c.startswith("S")})


def test_a_row_of_the_wrong_width_raises(archive, tmp_path):
    members, _, _ = archive
    members["Data/ONSUD_E128_SEP_2026_SW.csv"] = MEMBERS["Data/ONSUD_E128_SEP_2026_SW.csv"].read_bytes() + b"1,2,3\r\n"
    with pytest.raises(ValueError, match=r"ONSUD_E128_SEP_2026_SW.csv line 4: 3 cells, the header has 30"):
        onsud.load(FakeWarehouse(), tmp_path)


def test_search_reads_every_page(monkeypatch):
    # 118 items match on the portal and a page holds at most 100, so the newest can be on page two.
    pages = {
        "1": {"total": 118, "nextStart": 101, "results": [
            _item("ONS UPRN Directory (December 2025) (Epoch 123)", "cf1e4c08e78d48e387bcfab837f4e1d0")]},
        "101": {"total": 118, "nextStart": -1, "results": [
            _item("ONS UPRN Directory (September 2026) (Epoch 128)", "4198f5e0d6654d8a9661d0c15d4f912b")]},
    }
    asked = []

    def get_json(url, *, pause=0.0):
        query = parse_qs(urlparse(url).query)
        asked.append((query["start"][0], query["num"][0], pause))
        return pages[query["start"][0]]

    monkeypatch.setattr(onsud.http, "get_json", get_json)
    assert onsud.latest_item() == ("4198f5e0d6654d8a9661d0c15d4f912b", "September 2026 (Epoch 128)")
    assert asked == [("1", "100", 3), ("101", "100", 3)]
