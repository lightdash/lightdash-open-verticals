import csv
import io
import shutil
import zipfile
from pathlib import Path

import pytest

from loaders.sources import ofcom_broadband as ofcom
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "ofcom"
# The real header and 19 real rows (the first 10, then the first 3 Welsh, Scottish and Northern Irish) of each
# all-premises output area file, CRLF as published: Spring 2026 (202601, no byte order mark) and 2025 (202507).
SPRING_2026 = SAMPLES / "202601_fixed_oa_coverage_r1_sample.csv"
ANNUAL_2025 = SAMPLES / "202507_fixed_oa_coverage_r01_sample.csv"
RESIDENTIAL = SAMPLES / "202601_fixed_oa_res_coverage_r1_sample.csv"  # header and first 2 rows of the residential file
SMALL = {"E00": 10, "W00": 3, "S00": 3, "N20": 3}

SITE = "https://www.ofcom.org.uk"
SPRING_PAGE = SITE + "/phones-and-broadband/coverage-and-speeds/connected-nations-update-spring-2026"
ANNUAL_PAGE = SITE + "/phones-and-broadband/coverage-and-speeds/connected-nations-20252"
ANNUAL_DATA = ANNUAL_PAGE + "/data-downloads-2025"
ASSETS = SITE + "/siteassets/resources/documents/research-and-data/multi-sector/infrastructure-research"
SPRING_ZIP = ASSETS + "/connected-nations-spring-2026/202601_fixed_broadband_coverage_and_full_fibre_take-up-r1.zip?v=422620"
ANNUAL_ZIP = ASSETS + "/connected-nations-2025/202507_fixed_broadband_coverage_r01.zip?v=407830"
# Cut-downs of the real pages: each page's <title> and every link to a Connected Nations page or a zip, as published.
PAGES = {
    ofcom.INDEX: "infrastructure_research.html",
    SPRING_PAGE: "connected_nations_update_spring_2026.html",
    ANNUAL_PAGE: "connected_nations_20252.html",
    ANNUAL_DATA: "data_downloads_2025.html",
}


@pytest.fixture
def site(monkeypatch):
    served = {url: (SAMPLES / name).read_text(encoding="utf-8") for url, name in PAGES.items()}
    asked = []

    def get_text(url, **kwargs):
        asked.append(url)
        return served[url]

    monkeypatch.setattr(ofcom.http, "get_text", get_text)
    served["asked"] = asked
    return served


def _text(path: Path = SPRING_2026) -> str:
    return path.read_bytes().decode("utf-8")


def _rows(text: str | None = None, minimum=SMALL) -> list[list[str]]:
    return list(ofcom.rows(io.StringIO(text if text is not None else _text(), newline=""), minimum=minimum))


def _spring_zip(target: Path) -> Path:
    """Shaped like the Spring 2026 zip: one top folder (with a space and brackets), the output area CSVs in a subfolder."""
    top = "202601_fixed_broadband_coverage_and_full_fibre_take-up (v2)/"
    with zipfile.ZipFile(target, "w") as z:
        z.writestr(top, "")
        z.writestr(top + "202601_fixed_oa_coverage_r1/", "")
        z.write(RESIDENTIAL, top + "202601_fixed_oa_coverage_r1/202601_fixed_oa_res_coverage_r1.csv")
        z.write(SPRING_2026, top + "202601_fixed_oa_coverage_r1/202601_fixed_oa_coverage_r1.csv")
        z.write(RESIDENTIAL, top + "202601_fixed_laua_coverage_r1/202601_fixed_laua_coverage_r1.csv")
    return target


def _annual_zip(target: Path) -> Path:
    """Shaped like the 2025 zip: the output area CSVs sit in a zip inside the zip."""
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("202507_fixed_oa_coverage_r01/", "")
        z.write(ANNUAL_2025, "202507_fixed_oa_coverage_r01/202507_fixed_oa_coverage_r01.csv")
        z.write(RESIDENTIAL, "202507_fixed_oa_coverage_r01/202507_fixed_oa_res_coverage_r01.csv")
    with zipfile.ZipFile(target, "w") as z:
        z.writestr("202507_fixed_coverage_r01/", "")
        z.write(RESIDENTIAL, "202507_fixed_coverage_r01/202507_fixed_laua_coverage_r01.csv")
        z.writestr("202507_fixed_coverage_r01/202507_fixed_oa_coverage_r01.zip", inner.getvalue())
    return target


def test_release_is_first_connected_nations_link(site):
    # The first link on the index is a planned network deployments report; the spring update follows it.
    assert ofcom.newest_release() == SPRING_PAGE
    site[ofcom.INDEX] = site[ofcom.INDEX].replace('<a href="/phones-and-broadband/coverage-and-speeds/connected-nations-update-spring-2026">interim update</a>', "")
    assert ofcom.newest_release() == ANNUAL_PAGE


def test_release_raises_when_the_index_has_no_release(site):
    site[ofcom.INDEX] = site[ofcom.INDEX].replace("/coverage-and-speeds/connected-nations-", "/coverage-and-speeds/cn-")
    with pytest.raises(LookupError, match="connected-nations-"):
        ofcom.newest_release()


def test_zip_found_on_the_page_and_on_a_child_page(site):
    assert ofcom.find_zip(SPRING_PAGE) == (SPRING_ZIP, "Connected Nations update: Spring 2026")
    assert ANNUAL_DATA not in site["asked"]
    # The annual report keeps its files on the data downloads page; the Welsh (/cy/) copy is not followed.
    assert ofcom.find_zip(ANNUAL_PAGE) == (ANNUAL_ZIP, "Connected Nations 2025")
    assert site["asked"][-1] == ANNUAL_DATA


def test_no_matching_zip_raises(site):
    site[ANNUAL_DATA] = site[ANNUAL_DATA].replace("fixed_broadband_coverage", "fixed_coverage")
    with pytest.raises(LookupError, match="fixed_broadband_coverage"):
        ofcom.find_zip(ANNUAL_PAGE)


def test_two_different_zips_raise(site):
    site[SPRING_PAGE] = site[SPRING_PAGE].replace("202601_mobile_coverage_r1.zip", "202601_fixed_broadband_coverage-r2.zip")
    with pytest.raises(LookupError, match="2 different"):
        ofcom.find_zip(SPRING_PAGE)


def test_edition_names_the_report_and_the_snapshot_month(site):
    assert ofcom.edition() == "Connected Nations update: Spring 2026, 202601"


def test_member_found_flat_and_nested(tmp_path):
    flat = ofcom.extract_member(_spring_zip(tmp_path / "spring.zip"), tmp_path / "flat")
    assert flat.name == "202601_fixed_oa_coverage_r1.csv"
    assert flat.read_bytes() == SPRING_2026.read_bytes()
    nested = ofcom.extract_member(_annual_zip(tmp_path / "annual.zip"), tmp_path / "nested")
    assert nested.name == "202507_fixed_oa_coverage_r01.csv"
    assert nested.read_bytes() == ANNUAL_2025.read_bytes()


def test_no_matching_member_raises(tmp_path):
    with zipfile.ZipFile(tmp_path / "empty.zip", "w") as z:
        z.write(RESIDENTIAL, "202601_fixed_oa_coverage_r1/202601_fixed_oa_res_coverage_r1.csv")
    with pytest.raises(LookupError, match="_fixed_oa_coverage_"):
        ofcom.extract_member(tmp_path / "empty.zip", tmp_path / "out")


def test_header_is_the_published_one_and_columns_are_raw_names():
    assert ofcom.HEADER == next(csv.reader(io.StringIO(_text(), newline="")))
    assert len(ofcom.COLUMNS) == len(set(ofcom.COLUMNS)) == 37
    assert ofcom.COLUMNS[:4] == ["output_area", "all_premises", "all_matched_premises", "sfbb_availability_premises"]
    schema = dict(ofcom.SCHEMA)
    assert schema["output_area"] == "STRING"
    assert schema["all_premises"] == schema["number_of_premises_with_gigabit_availability"] == "INT64"
    assert schema["gigabit_availability_premises"] == schema["of_premises_with_0_2mbit_s_download_speed"] == "FLOAT64"
    assert sum(1 for _, t in ofcom.SCHEMA if t == "INT64") == 19


def test_rows_load_unchanged():
    rows = _rows()
    assert len(rows) == 19
    assert rows == list(csv.reader(io.StringIO(_text(), newline="")))[1:]
    assert rows[10][:4] == ["W00000001", "210", "208", "64.8"]


def test_the_2025_header_raises():
    # 2025 called column 12 "% of premises below the USO"; Spring 2026 renamed it, so the old layout stops the load.
    with pytest.raises(ValueError, match="position 12"):
        _rows(_text(ANNUAL_2025))


def test_byte_order_mark_is_removed(monkeypatch, tmp_path):
    with_mark = tmp_path / "with_mark.csv"
    with_mark.write_bytes(b"\xef\xbb\xbf" + SPRING_2026.read_bytes())
    monkeypatch.setattr(ofcom, "MINIMUM", SMALL)
    with with_mark.open(newline="", encoding=ofcom.ENCODING) as handle:
        rows = list(ofcom.rows(handle))
    assert rows[0][0] == "E00000001"


def test_output_area_is_unique():
    lines = _text().splitlines(keepends=True)
    with pytest.raises(ValueError, match="repeated output area E00000003"):
        _rows("".join(lines + [lines[2]]))


def test_unexpected_area_prefix_raises():
    with pytest.raises(ValueError, match="unexpected prefix K00"):
        _rows(_text().replace("N20000003,", "K00000003,", 1))


def test_too_few_areas_raise():
    with pytest.raises(ValueError, match="E00"):
        _rows(minimum={**SMALL, "E00": 11})


def test_a_count_that_is_not_a_whole_number_raises():
    with pytest.raises(ValueError, match=r"All Premises '119.5'"):
        _rows(_text().replace("E00000001,119,", "E00000001,119.5,", 1))


def test_a_percentage_that_is_not_a_number_raises():
    with pytest.raises(ValueError, match="'x'"):
        _rows(_text().replace("W00000001,210,208,64.8,", "W00000001,210,208,x,", 1))


def test_load_downloads_the_zip_and_replaces_the_table(site, monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append((url, target.name))
        return _spring_zip(target)

    monkeypatch.setattr(ofcom.http, "download", download)
    monkeypatch.setattr(ofcom, "MINIMUM", SMALL)
    client = FakeWarehouse()
    assert ofcom.load(client, tmp_path) == {"ofcom_broadband_coverage": 19}
    assert fetched == [(SPRING_ZIP, "202601_fixed_broadband_coverage_and_full_fibre_take-up-r1.zip")]
    assert client.tables["ofcom_broadband_coverage"] == _rows()
