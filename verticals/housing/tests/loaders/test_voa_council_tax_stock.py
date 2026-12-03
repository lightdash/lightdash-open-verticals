import csv
import io
import json
import re
import zipfile
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import govuk, voa_council_tax_stock as stock
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLES = FIXTURES / "council_tax"
PAGE = "government/statistics/council-tax-stock-of-properties-2026"
SNAPSHOT = date(2026, 3, 31)
SMALL = {"LSOA": 4, "MSOA": 3, "LAUA": 4}  # what the fixtures hold; the real guards ask for far more


def _sample(spec):
    return SAMPLES / f"{spec.member_stem.lower()}_sample.csv"


def _rows(spec, mutate=None):
    with _sample(spec).open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    if mutate:
        mutate(rows)
    return rows


def _lines(rows, *, bom=True):
    out = io.StringIO()
    csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(rows)
    return ("﻿" if bom else "") + out.getvalue()


def _convert(spec, tmp_path, rows=None, *, snapshot=SNAPSHOT, min_areas=SMALL):
    text = _lines(rows or _rows(spec))
    target = tmp_path / f"{spec.table}.csv"
    stats = stock.convert(io.StringIO(text), spec, target, snapshot=snapshot, min_areas=min_areas, name=f"{spec.member_stem}.csv")
    with target.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle)), stats


BAND, TYPE, PERIOD = stock.FILES


@pytest.fixture
def api(monkeypatch):
    served = {stock.COLLECTION: "council_tax/stock_collection.json", PAGE: "council_tax/stock_page.json"}

    def fake(url, **kwargs):
        path = url.removeprefix("https://www.gov.uk/api/content/")
        return json.loads((FIXTURES / served[path]).read_text())

    monkeypatch.setattr(govuk.http, "get_json", fake)


# --- finding the release and the three files ------------------------------------------------

def test_edition_is_the_year_and_the_page_update_date_so_a_correction_reloads(api, monkeypatch):
    assert stock.edition() == "2026, 2026-09-24"
    page = json.loads((FIXTURES / "council_tax/stock_page.json").read_text())
    page["public_updated_at"] = "2026-10-15T09:00:00+01:00"
    real = govuk.http.get_json
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: page if url.endswith(PAGE) else real(url, **kw))
    assert stock.edition() == "2026, 2026-10-15"


def test_release_year_is_read_from_the_path():
    assert stock.release_year("government/statistics/council-tax-stock-of-properties-2026") == 2026
    with pytest.raises(LookupError, match="no year"):
        stock.release_year("government/statistics/council-tax-stock-of-properties")


def test_files_are_found_by_title_prefix_not_file_name(api):
    items = govuk.attachments(PAGE)
    assert [govuk.find_attachment(items, title_startswith=spec.title_prefix).filename for spec in stock.FILES] == [
        "CTSOP_1_1.zip", "CTSOP_3_1__1_.zip", "CTSOP_4_1.zip"]
    # the 2025 edition named the same files differently; the titles still match
    renamed = [govuk.Attachment(a.title, a.url, a.filename.replace("_", ".")) for a in items]
    assert [govuk.find_attachment(renamed, title_startswith=spec.title_prefix).title[:8] for spec in stock.FILES] == [
        "CTSOP1.1", "CTSOP3.1", "CTSOP4.1"]


def test_snapshot_date_is_read_from_the_title_and_the_file_name():
    title = "CTSOP1.1: number of properties by Council Tax band, local authority and lower and middle super output area at 31 March 2026"
    assert stock.snapshot_from_title(title) == SNAPSHOT
    assert stock.snapshot_from_name("CTSOP_1_1/CTSOP1_1_2026_03_31.csv") == SNAPSHOT
    with pytest.raises(LookupError, match="no snapshot date"):
        stock.snapshot_from_title("CTSOP1.1: number of properties")
    with pytest.raises(LookupError, match="no snapshot date"):
        stock.snapshot_from_name("CTSOP_1_1/notes.xlsx")


# --- reading each file ----------------------------------------------------------------------

def test_the_three_headers_are_the_published_columns_in_file_order():
    assert stock.expected_header(BAND, 2026) == (
        ["geography", "ba_code", "ecode", "area_name"] + [f"band_{c}" for c in "abcdefghi"] + ["all_properties"])
    assert len(stock.expected_header(TYPE, 2026)) == 49
    period = stock.expected_header(PERIOD, 2026)
    assert len(period) == 36
    assert period[5:8] == ["bp_pre_1900", "bp_1900_1918", "bp_1919_1929"]
    assert period[-5:] == ["bp_2024", "bp_2025", "bp_2026", "bp_unkw", "all_properties"]
    assert stock.expected_header(PERIOD, 2027)[-3] == "bp_2027"


def test_suppressed_cells_become_empty_and_counts_stay_as_published(tmp_path):
    rows, _ = _convert(BAND, tmp_path)
    header = rows[0]
    assert header == stock.expected_header(BAND, 2026)
    assert not any(cell in ("[c]", "[z]") for row in rows for cell in row)
    england = next(r for r in rows if r[2] == "E92000001")
    assert england[header.index("band_i")] == "" and england[header.index("band_a")] == "6121370"
    assert england[1] == ""  # ba_code "N/A" at levels with no billing authority
    local = next(r for r in rows if r[0] == "LAUA")
    assert re.fullmatch(r"\d{4}", local[1])  # real billing authority code kept as text
    assert any(r[header.index("band_h")] == "" and r[0] == "MSOA" for r in rows)  # [c] in a small area


def test_a_byte_order_mark_does_not_stick_to_the_first_header(tmp_path):
    rows, _ = _convert(BAND, tmp_path)
    assert rows[0][0] == "geography"


def test_total_rows_are_kept_with_their_band_and_geography_labels(tmp_path):
    rows, stats = _convert(TYPE, tmp_path)
    header = rows[0]
    assert {r[header.index("band")] for r in rows[1:]} >= {"All", "A", "H", "I"}
    assert {r[0] for r in rows[1:]} == {"ENGWAL", "NATL", "REGL", "CTYMET", "LAUA", "MSOA", "LSOA", "UNMD"}
    assert len(stats["LSOA"]) == 4 and len(stats["UNMD"]) == 1


def test_the_build_period_file_reads_with_its_year_columns(tmp_path):
    rows, _ = _convert(PERIOD, tmp_path)
    assert rows[0][-3:] == ["bp_2026", "bp_unkw", "all_properties"]
    assert len(rows) - 1 == 167


def test_a_moved_column_raises_naming_it(tmp_path):
    def swap(rows):
        rows[0][4], rows[0][5] = rows[0][5], rows[0][4]
    with pytest.raises(ValueError, match=r"column 5 should be band_a, found band_b"):
        _convert(BAND, tmp_path, _rows(BAND, swap))


def test_a_new_build_period_column_raises(tmp_path):
    def grow(rows):
        for row in rows:
            row.insert(-3, "bp_2027" if row is rows[0] else "")
    with pytest.raises(ValueError, match=r"bp_2027"):
        _convert(PERIOD, tmp_path, _rows(PERIOD, grow))


def test_the_last_build_period_must_be_the_snapshot_year(tmp_path):
    with pytest.raises(ValueError, match=r"bp_2026"):
        _convert(PERIOD, tmp_path, snapshot=date(2025, 3, 31))


def test_a_wide_row_raises_naming_the_line(tmp_path):
    def widen(rows):
        rows[3].append("1")
    with pytest.raises(ValueError, match=r"line 4 has 15 cells"):
        _convert(BAND, tmp_path, _rows(BAND, widen))


def test_a_short_row_raises_naming_the_line(tmp_path):
    def cut(rows):
        del rows[2][-1]
    with pytest.raises(ValueError, match=r"line 3 has 13 cells"):
        _convert(BAND, tmp_path, _rows(BAND, cut))


@pytest.mark.parametrize("bad", ["12.5", "x", "1e3", "-4", " "])
def test_a_count_that_is_not_a_whole_number_raises(tmp_path, bad):
    def spoil(rows):
        rows[2][4] = bad
    with pytest.raises(ValueError, match=r"line 3.*band_a.*not a whole number"):
        _convert(BAND, tmp_path, _rows(BAND, spoil))


def test_a_blank_count_raises_instead_of_becoming_zero(tmp_path):
    def blank(rows):
        rows[2][4] = ""
    with pytest.raises(ValueError, match=r"line 3.*band_a"):
        _convert(BAND, tmp_path, _rows(BAND, blank))


def test_a_new_geography_stops_the_load(tmp_path):
    def add(rows):
        rows[3][0] = "PCON"
    with pytest.raises(ValueError, match=r"geography values added: \['PCON'\]"):
        _convert(BAND, tmp_path, _rows(BAND, add))


def test_a_new_band_stops_the_load(tmp_path):
    def add(rows):
        rows[3][4] = "J"
    with pytest.raises(ValueError, match=r"band values added: \['J'\]"):
        _convert(TYPE, tmp_path, _rows(TYPE, add))


def test_a_main_geography_gone_raises(tmp_path):
    def drop(rows):
        rows[:] = [r for r in rows if r[0] != "REGL"]
    with pytest.raises(ValueError, match=r"geography values missing: \['REGL'\]"):
        _convert(BAND, tmp_path, _rows(BAND, drop))


def test_a_main_band_gone_raises_but_band_i_is_optional(tmp_path):
    def drop_all(rows):
        rows[:] = [r for r in rows if r[4] != "All"]
    with pytest.raises(ValueError, match=r"band values missing: \['All'\]"):
        _convert(TYPE, tmp_path, _rows(TYPE, drop_all))

    def drop_i(rows):
        rows[:] = [r for r in rows if r[4] != "I"]
    _convert(TYPE, tmp_path, _rows(TYPE, drop_i))


def test_a_repeated_key_raises_naming_it(tmp_path):
    def repeat(rows):
        rows.append(list(rows[5]))
    with pytest.raises(ValueError, match=r"repeated key"):
        _convert(BAND, tmp_path, _rows(BAND, repeat))


def test_the_band_is_part_of_the_key_for_the_files_with_bands(tmp_path):
    rows, _ = _convert(TYPE, tmp_path)  # one row per area and band: fine
    assert len(rows) - 1 == 167

    def repeat(rows):
        rows.append(list(rows[4]))
    with pytest.raises(ValueError, match=r"repeated key"):
        _convert(TYPE, tmp_path, _rows(TYPE, repeat))


@pytest.mark.parametrize("level", ["LSOA", "MSOA", "LAUA"])
def test_too_few_areas_at_a_level_raises(tmp_path, level):
    with pytest.raises(ValueError, match=rf"{level}: only [0-9]+ area rows, expected at least 99"):
        _convert(BAND, tmp_path, min_areas={**SMALL, level: 99})


def test_the_real_minimums_are_the_agreed_ones():
    assert stock.MIN_AREAS == {"LSOA": 30000, "MSOA": 6500, "LAUA": 300}


def test_a_ba_code_that_is_neither_four_digits_nor_not_applicable_raises(tmp_path):
    def spoil(rows):
        next(r for r in rows if r[0] == "LAUA")[1] = "12"
    with pytest.raises(ValueError, match=r"ba_code.*'12'"):
        _convert(BAND, tmp_path, _rows(BAND, spoil))


def test_an_empty_area_code_raises(tmp_path):
    def spoil(rows):
        rows[3][2] = ""
    with pytest.raises(ValueError, match=r"line 4.*ecode"):
        _convert(BAND, tmp_path, _rows(BAND, spoil))


def test_a_file_with_no_data_raises(tmp_path):
    with pytest.raises(ValueError, match="no data rows"):
        _convert(BAND, tmp_path, [_rows(BAND)[0]])


# --- the load -------------------------------------------------------------------------------

def _zip(tmp_path, spec, rows=None, *, name=None, also=(), snapshot="2026_03_31"):
    archive = tmp_path / f"{spec.table}.zip"
    member = name or f"{spec.member_folder}/{spec.member_stem}_{snapshot}.csv"
    with zipfile.ZipFile(archive, "w") as z:
        for each in (member, *also):
            z.writestr(each, _lines(rows or _rows(spec)))
        z.writestr(f"{spec.member_folder}/{spec.member_stem}_CSV_table_notes.xlsx", b"notes")
    return archive


def _serve(monkeypatch, archives):
    """Make every download hand back the prepared zip for that attachment."""
    served = {}
    items = govuk.attachments(PAGE)
    for spec in stock.FILES:
        served[govuk.find_attachment(items, title_startswith=spec.title_prefix).url] = archives[spec.table]

    def download(url, target, **kw):
        target.write_bytes(served[url].read_bytes())
        return target

    monkeypatch.setattr(stock.http, "download", download)


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(stock, "MIN_AREAS", {"LSOA": 3, "MSOA": 3, "LAUA": 3})
    monkeypatch.setattr(stock, "_today", lambda: date(2026, 11, 26))


def _archives(tmp_path, **override):
    return {spec.table: override.get(spec.table) or _zip(tmp_path, spec) for spec in stock.FILES}


def test_load_writes_the_three_tables(api, small, monkeypatch, tmp_path):
    _serve(monkeypatch, _archives(tmp_path))
    wh = FakeWarehouse()
    loaded = stock.load(wh, tmp_path / "work")
    assert loaded == {"voa_council_tax_stock_band": 18, "voa_council_tax_stock_property_type": 167, "voa_council_tax_stock_build_period": 167}
    assert len(wh.tables["voa_council_tax_stock_band"]) == 18  # the header is skipped on load


def test_the_declared_tables_match_the_sources_file():
    assert [spec.table for spec in stock.FILES] == [
        "voa_council_tax_stock_band", "voa_council_tax_stock_property_type", "voa_council_tax_stock_build_period"]


def test_nothing_is_replaced_until_all_three_files_are_read(api, small, monkeypatch, tmp_path):
    def spoil(rows):
        rows[3][5] = "bad"
    broken = _zip(tmp_path, PERIOD, _rows(PERIOD, spoil))
    _serve(monkeypatch, _archives(tmp_path, voa_council_tax_stock_build_period=broken))
    wh = FakeWarehouse()
    wh.tables["voa_council_tax_stock_band"] = [["old"]]
    with pytest.raises(ValueError, match="not a whole number"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {"voa_council_tax_stock_band": [["old"]]}


def test_a_missing_attachment_raises_before_any_download(api, small, monkeypatch, tmp_path):
    page = json.loads((FIXTURES / "council_tax/stock_page.json").read_text())
    page["details"]["attachments"] = [a for a in page["details"]["attachments"] if not a["title"].startswith("CTSOP4.1")]
    monkeypatch.setattr(govuk.http, "get_json", lambda url, **kw: page if url.endswith(PAGE) else json.loads((FIXTURES / "council_tax/stock_collection.json").read_text()))
    monkeypatch.setattr(stock.http, "download", lambda *a, **k: pytest.fail("downloaded before every file was found"))
    wh = FakeWarehouse()
    with pytest.raises(LookupError, match="CTSOP4.1"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_zip_without_the_csv_raises_before_anything_is_replaced(api, small, monkeypatch, tmp_path):
    bad = _zip(tmp_path, PERIOD, name="CTSOP_4_1/readme.txt")
    _serve(monkeypatch, _archives(tmp_path, voa_council_tax_stock_build_period=bad))
    wh = FakeWarehouse()
    with pytest.raises(LookupError, match="0 files"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_zip_holding_the_csv_twice_raises(api, small, monkeypatch, tmp_path):
    bad = _zip(tmp_path, BAND, also=["CTSOP_1_1/CTSOP1_1_2025_03_31.csv"])
    _serve(monkeypatch, _archives(tmp_path, voa_council_tax_stock_band=bad))
    wh = FakeWarehouse()
    with pytest.raises(LookupError, match="2 files"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_file_dated_differently_from_its_title_raises(api, small, monkeypatch, tmp_path):
    old = _zip(tmp_path, BAND, snapshot="2025_03_31")
    _serve(monkeypatch, _archives(tmp_path, voa_council_tax_stock_band=old))
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match=r"2025-03-31.*2026-03-31"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_a_snapshot_from_another_year_than_the_release_raises(api, small):
    with pytest.raises(ValueError, match=r"snapshot 2025-03-31.*release is 2026"):
        stock.check_snapshot(date(2025, 3, 31), release=2026)


def test_the_newest_snapshot_must_be_this_years_once_the_september_release_is_out():
    stock.check_release_current(2026, date(2026, 11, 1))  # the release is due in September; a month of grace
    stock.check_release_current(2026, date(2027, 1, 5))   # until the next one is due, last year's is current
    stock.check_release_current(2026, date(2027, 11, 1))
    stock.check_release_current(2026, date(2026, 12, 31))
    with pytest.raises(ValueError, match=r"2025.*2026-11-02"):
        stock.check_release_current(2025, date(2026, 11, 2))
    with pytest.raises(ValueError, match=r"2026.*2027-11-02"):
        stock.check_release_current(2026, date(2027, 11, 2))


def test_a_release_more_than_a_year_old_raises(api, monkeypatch, tmp_path):
    monkeypatch.setattr(stock, "_today", lambda: date(2028, 1, 5))
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match=r"2026.*2028-01-05"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_areas_that_differ_between_files_raise_before_anything_is_replaced(api, small, monkeypatch, tmp_path):
    def drop(rows):
        keep = {r[2] for r in rows if r[0] == "LSOA"}
        victim = sorted(keep)[0]
        rows[:] = [r for r in rows if r[2] != victim]
    short = _zip(tmp_path, TYPE, _rows(TYPE, drop))
    _serve(monkeypatch, _archives(tmp_path, voa_council_tax_stock_property_type=short))
    wh = FakeWarehouse()
    with pytest.raises(ValueError, match=r"list different areas"):
        stock.load(wh, tmp_path / "work")
    assert wh.tables == {}


def test_every_area_must_carry_every_main_band(tmp_path):
    def drop(rows):
        victim = next(r for r in rows[1:] if r[0] == "LSOA")
        rows.remove(next(r for r in rows[1:] if r[2] == victim[2] and r[4] == "C"))
    for spec in (TYPE, PERIOD):
        with pytest.raises(ValueError, match=r"LSOA E01\d+ has no band C"):
            _convert(spec, tmp_path, _rows(spec, drop))


def test_a_band_i_is_not_required_of_every_area(tmp_path):
    rows, _ = _convert(TYPE, tmp_path)
    assert any(r[4] == "I" for r in rows[1:]) and any(r[4] == "H" and r[0] == "NATL" for r in rows[1:])


@pytest.mark.parametrize("spec,column", [(BAND, "band_c"), (TYPE, "annexe"), (PERIOD, "bp_2025")])
def test_a_count_column_that_is_entirely_suppressed_raises(tmp_path, spec, column):
    def blank(rows):
        at = rows[0].index(column)
        for row in rows[1:]:
            row[at] = "[c]"
    with pytest.raises(ValueError, match=rf"{column} has no value in any row"):
        _convert(spec, tmp_path, _rows(spec, blank))
