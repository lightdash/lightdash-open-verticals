import csv
from pathlib import Path

import pytest
from openpyxl import load_workbook

from loaders.sources import ons_rent_quartiles as quartiles
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "ons" / "ons_rent_quartiles_sample.xlsx"
FIXTURE_DATA_ROWS = 30  # 27 from the top of the sheet, plus one real row each with [c], [u] and [x] cells


def _rows(tmp_path):
    out = quartiles.convert(FIXTURE, tmp_path / "ons_rent_quartiles.csv")
    with out.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def test_raw_names_follow_the_sheet_headers():
    assert quartiles.COLUMNS[:8] == [
        "time_period", "area_code", "area_name", "region_or_country_name",
        "count_of_all_categories", "all_lower_quartile", "all_median", "all_upper_quartile"]
    assert quartiles.COLUMNS[-1] == "upper_quartile_four_or_more_bedrooms"
    assert len(quartiles.COLUMNS) == 28


def test_schema_keeps_labels_as_strings_and_the_rest_as_floats():
    schema = dict(quartiles.SCHEMA)
    assert [schema[c] for c in quartiles.COLUMNS[:4]] == ["STRING"] * 4
    assert {schema[c] for c in quartiles.COLUMNS[4:]} == {"FLOAT64"}


def test_every_fixture_row_is_written_under_the_header(tmp_path):
    rows = _rows(tmp_path)
    assert rows[0] == quartiles.COLUMNS
    assert len(rows) - 1 == FIXTURE_DATA_ROWS
    assert rows[1][:5] == ["2025-10-01", "E92000001", "England", "", "520104"]
    assert all(len(r) == 28 for r in rows)


def test_suppression_markers_become_empty_never_zero(tmp_path):
    out = quartiles.convert(FIXTURE, tmp_path / "ons_rent_quartiles.csv")
    text = out.read_text()
    assert not any(marker in text for marker in ("[c]", "[u]", "[x]", "[z]"))
    rows = _rows(tmp_path)[1:]
    assert any("" in r[4:] for r in rows)  # the real suppressed cells are empty
    assert not any(c in ("0", "0.0") for r in rows for c in r[4:])


def _altered(tmp_path, cell, value):
    book = load_workbook(FIXTURE)
    book["Table 1"][cell] = value
    target = tmp_path / "altered.xlsx"
    book.save(target)
    return target


def test_an_altered_header_cell_raises_naming_sheet_and_cell(tmp_path):
    file = _altered(tmp_path, "G3", "All Mean (£)")
    with pytest.raises(ValueError, match=r"Table 1: expected 'All Median \(£\)' at G3, found 'All Mean \(£\)'"):
        quartiles.convert(file, tmp_path / "out.csv")


def test_the_leading_space_in_the_published_first_price_header_is_tolerated(tmp_path):
    assert load_workbook(FIXTURE)["Table 1"]["F3"].value == " All Lower Quartile (£)"
    quartiles.convert(FIXTURE, tmp_path / "out.csv")


def test_edition_is_the_ons_release_date(monkeypatch):
    monkeypatch.setattr(quartiles.ons, "release_date", lambda path: "2026-11-18" if path == quartiles.DATASET else "")
    assert quartiles.edition() == "2026-11-18"


def test_load_downloads_the_current_file_and_replaces_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(quartiles.ons, "current_file_url", lambda path: "https://example.test/q.xlsx")

    def download(url, target, **kwargs):
        target.write_bytes(FIXTURE.read_bytes())
        return target

    monkeypatch.setattr(quartiles.http, "download", download)
    monkeypatch.setattr(quartiles.ons, "release_date", lambda path: "2026-11-18")
    checked = []
    monkeypatch.setattr(quartiles, "check_window", lambda rows, *, released: checked.append(released))
    wh = FakeWarehouse()
    assert quartiles.load(wh, tmp_path) == {"ons_rent_quartiles": FIXTURE_DATA_ROWS}
    assert checked == ["2026-11-18"]


def test_the_publishers_caveat_is_in_the_module_docstring():
    assert "not directly comparable with estimates for other time periods" in quartiles.__doc__


# fix round 1

def _months(first, count):
    year, month = first
    out = []
    for _ in range(count):
        out.append(f"{year:04d}-{month:02d}-01")
        year, month = (year, month + 1) if month < 12 else (year + 1, 1)
    return out


def _window_rows(months):
    return [[m, "E06000001", "Hartlepool"] + [""] * 25 for m in months]


def test_twelve_consecutive_months_are_accepted():
    quartiles.check_window(_window_rows(_months((2025, 10), 12)), released="2026-11-18")


def test_a_longer_window_raises():
    with pytest.raises(ValueError, match="13 months.*exactly 12"):
        quartiles.check_window(_window_rows(_months((2025, 9), 13)), released="2026-11-18")


def test_a_shorter_window_raises():
    with pytest.raises(ValueError, match="11 months"):
        quartiles.check_window(_window_rows(_months((2025, 10), 11)), released="2026-11-18")


def test_twelve_months_with_a_gap_raises():
    months = _months((2025, 10), 5) + _months((2026, 4), 7)
    with pytest.raises(ValueError, match="gap.*2026-02-01.*2026-04-01"):
        quartiles.check_window(_window_rows(months), released="2026-11-18")


def test_stale_data_raises_naming_both_dates():
    with pytest.raises(ValueError, match=r"2025-09-01.*2026-11-18"):
        quartiles.check_window(_window_rows(_months((2024, 10), 12)), released="2026-11-18")


def test_convert_with_a_release_date_checks_the_window(tmp_path):
    with pytest.raises(ValueError, match="newest month"):
        quartiles.convert(FIXTURE, tmp_path / "o.csv", released="2027-11-18")


def test_the_cadence_is_recorded_as_not_announced():
    from loaders.registry import load_sources
    entry = next(s for s in load_sources() if s.id == "ons_rent_quartiles")
    assert entry.cadence == "not announced"
