import shutil
from pathlib import Path

import pytest

from loaders.sources import welsh_deprivation as wales
from tests.loaders import ods
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "deprivation"
# The two data sheets of the real ranks workbook: title rows, header and the first 20 neighbourhoods.
SAMPLE = SAMPLES / "wimd-2025-ranks_sample.ods"
PAGE_HTML = SAMPLES / "wimd_2025_page_sample.html"  # the documents block of the real 2025 page
RANKS_URL = "https://www.gov.wales/sites/default/files/statistics-and-research/2025-11/wimd-2025-index-and-domain-ranks-by-small-area.ods"
SMALL = {"W01": 20}


def _spoilt(tmp_path, change) -> Path:
    book = ods.read_all(SAMPLE)
    change(book)
    return ods.write(tmp_path / "spoilt.ods", book)


def test_columns_are_the_ones_the_brief_names():
    assert wales.COLUMNS == [
        "lsoa_code", "lsoa_name", "local_authority_name", "overall_rank", "income_rank", "employment_rank",
        "health_rank", "education_rank", "access_to_services_rank", "housing_rank", "community_safety_rank",
        "physical_environment_rank", "overall_decile", "overall_quintile", "overall_quartile", "overall_deprivation_group",
    ]
    schema = dict(wales.SCHEMA)
    assert [schema[c] for c in wales.COLUMNS[:3]] == ["STRING"] * 3
    assert {schema[c] for c in wales.COLUMNS[3:]} == {"INT64"}


def test_reads_both_sheets_into_one_row_per_neighbourhood_with_whole_number_ranks():
    rows = wales.read(SAMPLE, areas=SMALL)
    assert len(rows) == 20
    assert rows[0] == ["W01000003", "Amlwch Port", "Isle of Anglesey", "570", "407", "589", "566", "607", "1301",
                       "618", "582", "820", "3", "2", "2", "3"]
    assert all(len(r) == 16 for r in rows)


def test_expected_headers_keep_the_published_trailing_spaces():
    assert wales.RANKS_HEADER[3] == "WIMD 2025 "
    assert wales.RANKS_HEADER[-1] == " "
    assert wales.GROUPS_HEADER[3] == "WIMD 2025 overall rank "


def test_headers_without_their_trailing_spaces_still_pass_through_sheets_expect(tmp_path):
    def strip(book):
        book["WIMD_2025_ranks"][2] = [c.strip() for c in book["WIMD_2025_ranks"][2]]
        book["Deciles_quintiles_quartiles"][3] = [c.strip() for c in book["Deciles_quintiles_quartiles"][3]]

    assert wales.read(_spoilt(tmp_path, strip), areas=SMALL) == wales.read(SAMPLE, areas=SMALL)


def test_a_renamed_header_raises_naming_the_sheet_and_cell(tmp_path):
    def rename(book):
        book["WIMD_2025_ranks"][2][8] = "Access to services and housing"

    with pytest.raises(ValueError, match=r"WIMD_2025_ranks: expected 'Access to Services' at I3"):
        wales.read(_spoilt(tmp_path, rename), areas=SMALL)


def test_a_new_column_after_the_last_raises(tmp_path):
    def add(book):
        book["Deciles_quintiles_quartiles"][3].append("WIMD 2025 overall score")

    with pytest.raises(ValueError, match=r"Deciles_quintiles_quartiles: expected '' at I4"):
        wales.read(_spoilt(tmp_path, add), areas=SMALL)


def test_the_overall_rank_must_agree_between_the_sheets(tmp_path):
    def change(book):
        book["Deciles_quintiles_quartiles"][4][3] = 571.0

    with pytest.raises(ValueError, match=r"W01000003.*570.*571"):
        wales.read(_spoilt(tmp_path, change), areas=SMALL)


def test_the_sheets_must_list_the_same_neighbourhoods(tmp_path):
    def drop(book):
        del book["Deciles_quintiles_quartiles"][-1]

    with pytest.raises(ValueError, match="not in Deciles_quintiles_quartiles"):
        wales.read(_spoilt(tmp_path, drop), areas=SMALL)


def test_a_rank_that_is_not_whole_raises(tmp_path):
    def change(book):
        book["WIMD_2025_ranks"][3][4] = 407.5

    with pytest.raises(ValueError, match=r"WIMD_2025_ranks E4.*407.5"):
        wales.read(_spoilt(tmp_path, change), areas=SMALL)


def test_a_blank_rank_raises(tmp_path):
    def change(book):
        book["WIMD_2025_ranks"][3][6] = ""

    with pytest.raises(ValueError, match=r"WIMD_2025_ranks G4"):
        wales.read(_spoilt(tmp_path, change), areas=SMALL)


def test_1917_welsh_neighbourhoods_are_required():
    assert wales.AREAS == {"W01": 1_917}
    with pytest.raises(ValueError, match=r"W01: 20 distinct codes, expected 1917"):
        wales.read(SAMPLE)


def test_the_ranks_link_is_found_by_file_name():
    assert wales.PAGE == "https://www.gov.wales/welsh-index-multiple-deprivation-2025"
    assert wales.file_url(PAGE_HTML.read_text()) == RANKS_URL


def test_the_link_is_found_when_its_month_folder_changes():
    html = PAGE_HTML.read_text().replace("2025-11/wimd-2025-index-and-domain-ranks", "2026-03/wimd-2025-index-and-domain-ranks")
    assert wales.file_url(html) == RANKS_URL.replace("2025-11", "2026-03")


def test_a_relative_link_is_made_absolute():
    html = PAGE_HTML.read_text().replace(f'href="{RANKS_URL}"', 'href="/sites/default/files/statistics-and-research/2025-11/wimd-2025-index-and-domain-ranks-by-small-area.ods"')
    assert wales.file_url(html) == RANKS_URL


def test_a_page_without_the_link_raises():
    html = PAGE_HTML.read_text().replace(RANKS_URL, "")
    with pytest.raises(LookupError, match="wimd-2025-index-and-domain-ranks-by-small-area.ods"):
        wales.file_url(html)


def test_a_page_with_two_different_links_raises():
    html = PAGE_HTML.read_text() + f'<a href="{RANKS_URL.replace("2025-11", "2026-01")}">again</a>'
    with pytest.raises(LookupError, match="2 links"):
        wales.file_url(html)


@pytest.fixture
def page(monkeypatch):
    seen = {}

    def get_text(url, **kwargs):
        seen["page"] = url
        return PAGE_HTML.read_text()

    def last_modified(url):
        seen["file"] = url
        return "2025-11-26"

    monkeypatch.setattr(wales.http, "get_text", get_text)
    monkeypatch.setattr(wales.http, "last_modified", last_modified)
    return seen


def test_edition_is_the_year_and_the_files_last_modified_date(page):
    assert wales.edition() == "2025, 2025-11-26"
    assert page == {"page": wales.PAGE, "file": RANKS_URL}


def test_edition_raises_when_the_file_has_no_date(page, monkeypatch):
    monkeypatch.setattr(wales.http, "last_modified", lambda url: None)
    with pytest.raises(LookupError, match="Last-Modified"):
        wales.edition()


def test_load_downloads_the_linked_file_and_replaces_the_table(page, monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append(url)
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(wales.http, "download", download)
    monkeypatch.setattr(wales, "AREAS", SMALL)
    client = FakeWarehouse()
    assert wales.load(client, tmp_path) == {"welsh_deprivation": 20}
    assert fetched == [RANKS_URL]
    assert client.tables["welsh_deprivation"][0][:4] == ["W01000003", "Amlwch Port", "Isle of Anglesey", "570"]
