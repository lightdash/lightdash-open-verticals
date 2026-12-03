import csv
import io
import json
import shutil
import zipfile
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import govuk, moj_possessions as moj
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLE = FIXTURES / "moj_la_sample.csv"
RELEASE = (2026, 3)
PAGE = "government/statistics/mortgage-and-landlord-possession-statistics-july-to-september-2026"


@pytest.fixture
def api(monkeypatch):
    """Serve the saved gov.uk content API responses."""
    served = {moj.COLLECTION: "govuk/collection.json", PAGE: "govuk/page.json"}

    def fake(url, **kwargs):
        path = url.removeprefix("https://www.gov.uk/api/content/")
        return json.loads((FIXTURES / served[path]).read_text())

    monkeypatch.setattr(govuk.http, "get_json", fake)


def _rows(mutate=None):
    rows = list(csv.reader(SAMPLE.read_text().splitlines(keepends=True)))
    if mutate:
        mutate(rows)
    return rows


def _lines(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\r\n").writerows(rows)
    return out.getvalue().splitlines(keepends=True)


def _read(rows=None, release=RELEASE, min_areas=2, first=(2025, 1)):
    return moj.read_possessions(_lines(rows or _rows()), release=release, min_areas=min_areas, first=first)


# --- finding the release -------------------------------------------------------------------

def test_edition_is_the_quarter_in_the_newest_release_path(api):
    assert moj.edition() == "july-to-september-2026"


def test_a_page_with_no_quarter_in_its_path_raises_instead_of_loading(monkeypatch):
    documents = [
        {"title": "Mortgage and landlord possession statistics: guidance", "base_path": "/guidance"},
        {"title": "Mortgage and landlord possession statistics: April to June 2026",
         "base_path": "/government/statistics/mortgage-and-landlord-possession-statistics-april-to-june-2026"},
    ]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {"documents": documents}})
    # a guidance page whose title shares the prefix is caught because its path names no quarter
    with pytest.raises(LookupError, match="no quarter"):
        moj.edition()


def test_a_collection_entry_with_another_title_is_skipped(monkeypatch):
    documents = [
        {"title": "Methodology note", "base_path": "/methodology"},
        {"title": "Mortgage and landlord possession statistics: April to June 2026",
         "base_path": "/government/statistics/mortgage-and-landlord-possession-statistics-april-to-june-2026"},
    ]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: {"links": {"documents": documents}})
    assert moj.edition() == "april-to-june-2026"


def test_release_quarter_is_read_from_the_path():
    assert moj.release_quarter("government/statistics/x-october-to-december-2025") == (2025, 4)
    assert moj.release_quarter("x-january-to-march-2026") == (2026, 1)


# --- reading the file ----------------------------------------------------------------------

def test_rows_keep_zero_counts_absent_and_codes_as_published():
    rows, newest = _read()
    assert newest == RELEASE
    assert len(rows) == 389
    assert any(row[4] == "1000" for row in rows)  # "Not Identified" kept as published


def test_header_is_checked_by_name_and_position():
    def swap(rows):
        rows[0][4] = "area_code"
    with pytest.raises(ValueError, match=r"column 5.*la_code.*area_code"):
        _read(_rows(swap))


def test_a_wide_row_raises_naming_the_line():
    def widen(rows):
        rows[3].append("x")
    with pytest.raises(ValueError, match="line 4 has 10 cells"):
        _read(_rows(widen))


def test_a_non_numeric_value_raises_naming_the_line():
    def spoil(rows):
        rows[2][8] = "1e3"
    with pytest.raises(ValueError, match="line 3.*value.*1e3"):
        _read(_rows(spoil))


def test_a_blank_value_raises_instead_of_becoming_zero():
    def blank(rows):
        rows[2][8] = ""
    with pytest.raises(ValueError, match="line 3.*value"):
        _read(_rows(blank))


def test_newest_quarter_must_match_the_release():
    with pytest.raises(ValueError, match=r"newest quarter in the data is 2026 Q3.*2026 Q4"):
        _read(release=(2026, 4))


def test_data_newer_than_the_release_raises():
    with pytest.raises(ValueError, match=r"newest quarter in the data is 2026 Q3.*2026 Q2"):
        _read(release=(2026, 2))


def test_a_missing_quarter_raises():
    def drop_q1(rows):
        rows[:] = [r for r in rows if (r[0], r[1]) != ("2026", "Q1")]
    with pytest.raises(ValueError, match=r"gap in the quarters between 2025 Q4 and 2026 Q2"):
        _read(_rows(drop_q1))


def test_a_repeated_natural_key_raises_naming_it():
    def repeat(rows):
        rows.append(list(rows[1]))
    with pytest.raises(ValueError, match=r"repeated key.*2025.*Q1.*Accelerated_Landlord.*Claims.*1000"):
        _read(_rows(repeat))


def test_a_name_change_on_the_same_code_is_still_a_repeat():
    def rename(rows):
        row = list(rows[1])
        row[5] = "Some other name"
        rows.append(row)
    # same natural key with a different name is still a repeat: the key is the code, not the name
    with pytest.raises(ValueError, match="repeated key"):
        _read(_rows(rename))


def test_too_few_local_authorities_in_the_newest_quarter_raises():
    with pytest.raises(ValueError, match="only 2 local authority code rows, expected at least 300"):
        moj.read_possessions(_lines(_rows()), release=RELEASE, first=(2025, 1))


def test_an_unknown_quarter_label_raises():
    def spoil(rows):
        rows[1][1] = "Q5"
    with pytest.raises(ValueError, match="line 2.*quarter.*Q5"):
        _read(_rows(spoil))


# --- loading -------------------------------------------------------------------------------

def _zip(path: Path, members: dict[str, bytes]):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)


def _serve_zip(monkeypatch, tmp_path, members):
    archive = tmp_path / "served.zip"
    _zip(archive, members)
    downloaded = []

    def download(url, target, **kw):
        downloaded.append(url)
        return Path(shutil.copy(archive, target))

    monkeypatch.setattr(moj.http, "download", download)
    monkeypatch.setattr(moj, "MIN_AREAS", 2)
    monkeypatch.setattr(moj, "FIRST_QUARTER", (2025, 1))
    monkeypatch.setattr(moj, "_today", lambda: date(2026, 11, 26))
    return downloaded


def test_load_downloads_the_main_csvs_zip_and_replaces_the_table(api, monkeypatch, tmp_path):
    downloaded = _serve_zip(monkeypatch, tmp_path, {moj.MEMBER: SAMPLE.read_bytes(), "MAP_CSV.csv": b"x\n"})
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    assert moj.load(wh, tmp_path / "work") == {"moj_possessions": 389}
    # the page also lists two spreadsheets, so the zip is chosen by its file name
    assert downloaded == ["https://assets.publishing.service.gov.uk/media/6af44be38041fe64414e54c3/Main_CSVs.zip"]
    assert wh.tables["moj_possessions"][0][:5] == ["2025", "Q1", "Accelerated_Landlord", "Claims", "1000"]


def test_a_missing_zip_member_raises_before_anything_is_replaced(api, monkeypatch, tmp_path):
    _serve_zip(monkeypatch, tmp_path, {"court CSV.csv": b"x\n"})
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    wh.tables["moj_possessions"] = [["old"]]
    with pytest.raises(LookupError, match=r"LA CSV\.csv.*court CSV\.csv"):
        moj.load(wh, tmp_path / "work")
    assert wh.tables["moj_possessions"] == [["old"]]


def test_a_stale_file_raises_before_anything_is_replaced(api, monkeypatch, tmp_path):
    old = SAMPLE.read_text().replace("2026,Q3", "2026,Q2")
    _serve_zip(monkeypatch, tmp_path, {moj.MEMBER: old.encode()})
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match="newest quarter in the data is 2026 Q2"):
        moj.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_zip_holding_the_member_twice_raises_before_anything_is_replaced(api, monkeypatch, tmp_path):
    archive = tmp_path / "served.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(moj.MEMBER, SAMPLE.read_bytes())
        with pytest.warns(UserWarning):
            z.writestr(moj.MEMBER, SAMPLE.read_bytes())
    monkeypatch.setattr(moj.http, "download", lambda url, target, **kw: Path(shutil.copy(archive, target)))
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(LookupError, match=r"2 files named LA CSV\.csv"):
        moj.load(wh, tmp_path / "work")
    assert wh.tables == {}


# --- categories ----------------------------------------------------------------------------

def test_a_new_possession_type_stops_the_load():
    def add(rows):
        rows[1][2] = "Bailiff_Led"
    with pytest.raises(ValueError, match=r"possession_type.*added.*Bailiff_Led"):
        _read(_rows(add))


def test_a_new_possession_action_stops_the_load():
    def add(rows):
        rows[1][3] = "Evictions"
    with pytest.raises(ValueError, match=r"possession_action.*added.*Evictions"):
        _read(_rows(add))


def test_a_main_possession_type_gone_from_the_file_raises():
    with pytest.raises(ValueError, match=r"possession_type.*missing.*Mortgage"):
        _read([r for r in _rows() if r[2] != "Mortgage"])


def test_an_action_missing_from_the_newest_quarter_raises():
    def drop(rows):
        rows[:] = [r for r in rows if not ((r[0], r[1]) == ("2026", "Q3") and r[3] == "Warrants")]
    with pytest.raises(ValueError, match=r"2026 Q3.*possession_action.*Warrants"):
        _read(_rows(drop))


def test_other_is_allowed_but_not_required():
    # `Other` type and action are rare; the sample has the type and not the action
    assert _read()[1] == RELEASE


# --- the first quarter and how old the release is ------------------------------------------

def test_a_series_that_no_longer_starts_in_2003_q1_raises():
    with pytest.raises(ValueError, match=r"series should start at 2003 Q1 but starts at 2025 Q1"):
        _read(first=moj.FIRST_QUARTER)


def test_a_release_more_than_two_quarters_old_raises():
    # the quarter ended on 30 September 2026
    moj.check_release_current((2026, 3), date(2027, 3, 30))
    with pytest.raises(ValueError, match=r"2026 Q3.*ended more than two quarters before 2027-04-01"):
        moj.check_release_current((2026, 3), date(2027, 4, 1))


def test_an_old_release_stops_the_load(api, monkeypatch, tmp_path):
    _serve_zip(monkeypatch, tmp_path, {moj.MEMBER: SAMPLE.read_bytes()})
    monkeypatch.setattr(moj, "_today", lambda: date(2027, 6, 1))
    (tmp_path / "work").mkdir()
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match="ended more than two quarters before 2027-06-01"):
        moj.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_non_ascii_digit_in_value_raises():
    def spoil(rows):
        rows[2][8] = "٣"
    with pytest.raises(ValueError, match="line 3.*value"):
        _read(_rows(spoil))
