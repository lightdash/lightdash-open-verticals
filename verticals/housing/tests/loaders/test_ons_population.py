import json
import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from loaders import checks
from loaders.sources import ons
from loaders.sources import ons_population as pop
from tests.loaders.fakes import FakeWarehouse

FIX = Path(__file__).resolve().parents[1] / "fixtures"
SAMPLES = FIX / "population"
# MYE4 is the real sheet's eight title and header rows and 18 real areas (UK, GB, England and Wales, countries,
# a region, counties and authorities). Each neighbourhood workbook keeps its real sheet names, each data sheet its
# three title rows, header and the same ten real neighbourhoods (the first eight English and first two Welsh).
MYE4 = SAMPLES / "mye25tablesuk_sample.xlsx"
WORKBOOKS = {
    "sapelsoasyoa20112014.xlsx": SAMPLES / "sapelsoasyoa20112014_sample.xlsx",
    "sapelsoasyoa20152018.xlsx": SAMPLES / "sapelsoasyoa20152018_sample.xlsx",
    "sapelsoasyoa20192022.xlsx": SAMPLES / "sapelsoasyoa20192022_sample.xlsx",
    "sapelsoasyoa20222024.xlsx": SAMPLES / "sapelsoasyoa20222024_sample.xlsx",
}
SMALL = {"E01": 8, "W01": 2}
RELEASED = {  # each edition's own release date, as the ONS edition pages give them
    "sapelsoasyoa20112014.xlsx": "2024-11-25",
    "sapelsoasyoa20152018.xlsx": "2024-11-25",
    "sapelsoasyoa20192022.xlsx": "2024-11-25",
    "sapelsoasyoa20222024.xlsx": "2025-11-07",
}
LSOA_LANDING_RELEASED = "2025-11-07"


def _spoilt(tmp_path, source: Path, change, name: str = "spoilt.xlsx") -> Path:
    book = load_workbook(source)
    change(book)
    target = tmp_path / name
    book.save(target)
    return target


def _all(names=WORKBOOKS):
    return [(WORKBOOKS[n], n, RELEASED[n]) for n in names]


# Local authorities (MYE4)


def test_columns_are_the_ones_the_brief_names():
    assert pop.LA_COLUMNS == ["area_code", "area_name", "geography", "year", "population"]
    assert pop.LSOA_COLUMNS == ["lsoa_code", "lsoa_name", "local_authority_code", "year", "population", "edition_released"]
    assert dict(pop.LA_SCHEMA) == {"area_code": "STRING", "area_name": "STRING", "geography": "STRING",
                                   "year": "INT64", "population": "INT64"}
    assert dict(pop.LSOA_SCHEMA) == {"lsoa_code": "STRING", "lsoa_name": "STRING", "local_authority_code": "STRING",
                                     "year": "INT64", "population": "INT64", "edition_released": "DATE"}


def test_mye4_gives_one_row_per_area_and_year():
    rows = pop.read_local_authorities(MYE4, year=2025)
    assert len(rows) == 18 * 15
    assert ["K04000001", "ENGLAND AND WALES", "Country", "2024", "61785119"] in rows
    assert ["E06000001", "Hartlepool", "Unitary Authority", "2025", "99656"] in rows
    assert ["E06000001", "Hartlepool", "Unitary Authority", "2011", "92088"] in rows
    assert {r[3] for r in rows} == {str(y) for y in range(2011, 2026)}


def test_local_authority_edition_is_chosen_by_slug_not_order(monkeypatch):
    landing = json.loads((FIX / "ons" / "population_landing.json").read_text())
    assert not landing["datasets"][0]["uri"].endswith("/mid2025")
    seen = []

    def get_json(url, *, pause=0.0):
        seen.append(url)
        if url == f"{ons.BASE}{pop.LA_DATASET}/data":
            return landing
        return {"downloads": [{"file": "mye25tablesuk.xlsx"}]}

    monkeypatch.setattr(ons.http, "get_json", get_json)
    monkeypatch.setattr(ons.time, "sleep", lambda s: None)
    assert pop.local_authority_file() == (
        f"{ons.BASE}/file?uri={pop.LA_DATASET}/mid2025/mye25tablesuk.xlsx", 2025)
    assert seen[-1] == f"{ons.BASE}{pop.LA_DATASET}/mid2025/data"


def test_mye4_unpivots_a_new_year_column(tmp_path):
    def add_2026(book):
        sheet = book["MYE4"]
        sheet.insert_cols(4)
        sheet["D8"] = "Mid-2026"
        for row in range(9, sheet.max_row + 1):
            sheet.cell(row=row, column=4, value=1000 + row)

    rows = pop.read_local_authorities(_spoilt(tmp_path, MYE4, add_2026), year=2026)
    assert len(rows) == 18 * 16
    assert ["K02000001", "UNITED KINGDOM", "Country", "2026", "1009"] in rows
    assert ["K02000001", "UNITED KINGDOM", "Country", "2025", "69483939"] in rows


def test_mye4_newest_year_must_be_the_editions_year():
    with pytest.raises(ValueError, match="2026"):
        pop.read_local_authorities(MYE4, year=2026)


def test_mye4_moved_header_raises_naming_the_cell(tmp_path):
    def rename(book):
        book["MYE4"]["C8"] = "Area type"

    with pytest.raises(ValueError, match=r"MYE4: expected 'Geography' at C8"):
        pop.read_local_authorities(_spoilt(tmp_path, MYE4, rename), year=2025)


def test_mye4_no_data_becomes_empty_and_other_text_raises(tmp_path):
    def mark(book):
        book["MYE4"]["E9"] = "No data"

    rows = pop.read_local_authorities(_spoilt(tmp_path, MYE4, mark), year=2025)
    assert ["K02000001", "UNITED KINGDOM", "Country", "2024", ""] in rows

    def text(book):
        book["MYE4"]["E9"] = "about 69 million"

    with pytest.raises(ValueError, match=r"MYE4.*about 69 million"):
        pop.read_local_authorities(_spoilt(tmp_path, MYE4, text), year=2025)


def test_mye4_must_start_in_2011_without_gaps(tmp_path):
    def drop_2015(book):
        book["MYE4"].delete_cols(14)  # column N is Mid-2015

    with pytest.raises(ValueError, match="gap in the years between 2014 and 2016"):
        pop.read_local_authorities(_spoilt(tmp_path, MYE4, drop_2015), year=2025)


# Neighbourhoods (LSOA workbooks)


def test_neighbourhood_rows_take_the_total_column_only():
    rows = pop.neighbourhoods(_all(["sapelsoasyoa20222024.xlsx"]), areas=SMALL)
    assert len(rows) == 3 * 10
    assert rows[0] == ["E01011949", "Hartlepool 009A", "E06000001", "2022", "1876", "2025-11-07"]
    assert ["W01000004", "Isle of Anglesey 001B", "W06000001", "2024"] == [*rows[-1][:4]]
    assert all(len(r) == 6 for r in rows)


def test_only_matching_file_names_are_read(monkeypatch, tmp_path):
    editions = json.loads((FIX / "ons" / "lsoa_editions.json").read_text())
    lsoa_landing = json.loads((FIX / "ons" / "lsoa_landing.json").read_text())
    la_landing = json.loads((FIX / "ons" / "population_landing.json").read_text())

    def get_json(url, *, pause=0.0):
        path = url.removeprefix(ons.BASE).removesuffix("/data")
        if path == pop.LSOA_DATASET:
            return lsoa_landing
        if path == pop.LA_DATASET:
            return la_landing
        if path.startswith(pop.LA_DATASET):
            return {"downloads": [{"file": "mye25tablesuk.xlsx"}]}
        return editions[path]

    fetched = []

    def download(url, target, **kwargs):
        name = url.rsplit("/", 1)[-1]
        fetched.append(name)
        shutil.copy(MYE4 if name == "mye25tablesuk.xlsx" else WORKBOOKS[name], target)
        return target

    monkeypatch.setattr(ons.http, "get_json", get_json)
    monkeypatch.setattr(ons.time, "sleep", lambda s: None)
    monkeypatch.setattr(pop.time, "sleep", lambda s: None)
    monkeypatch.setattr(pop.http, "download", download)
    monkeypatch.setattr(pop, "AREAS", SMALL)
    client = FakeWarehouse()
    assert pop.load(client, tmp_path) == {"population_local_authority": 18 * 15, "population_lsoa": 14 * 10}
    assert sorted(fetched) == sorted(["mye25tablesuk.xlsx", *WORKBOOKS])
    years = sorted({int(r[3]) for r in client.tables["population_lsoa"]})
    assert years == list(range(2011, 2025))
    assert ["E01011949", "Hartlepool 009A", "E06000001", "2022", "1876", "2025-11-07"] in client.tables["population_lsoa"]


def test_revised_year_comes_from_the_later_release():
    for order in (["sapelsoasyoa20192022.xlsx", "sapelsoasyoa20222024.xlsx"],
                  ["sapelsoasyoa20222024.xlsx", "sapelsoasyoa20192022.xlsx"]):
        rows = pop.neighbourhoods(_all(order), areas=SMALL)
        mid_2022 = [r for r in rows if r[3] == "2022"]
        assert len(mid_2022) == 10
        assert mid_2022[0] == ["E01011949", "Hartlepool 009A", "E06000001", "2022", "1876", "2025-11-07"]
        assert {r[5] for r in mid_2022} == {"2025-11-07"}
        assert ["E01011949", "Hartlepool 009A", "E06000001", "2021", "1854", "2024-11-25"] in rows
        assert len(rows) == 6 * 10


def test_a_year_in_two_workbooks_released_the_same_day_raises():
    books = [(WORKBOOKS["sapelsoasyoa20192022.xlsx"], "sapelsoasyoa20192022.xlsx", "2025-11-07"),
             (WORKBOOKS["sapelsoasyoa20222024.xlsx"], "sapelsoasyoa20222024.xlsx", "2025-11-07")]
    with pytest.raises(ValueError, match="mid-2022 is in two workbooks released on 2025-11-07"):
        pop.neighbourhoods(books, areas=SMALL)


def test_a_newer_workbook_carrying_an_older_date_raises():
    """Edition dates are unreliable (ONS dates edition mid2014 2013-11-26), so release order is checked against end years."""
    books = [(WORKBOOKS["sapelsoasyoa20192022.xlsx"], "sapelsoasyoa20192022.xlsx", "2024-11-25"),
             (WORKBOOKS["sapelsoasyoa20222024.xlsx"], "sapelsoasyoa20222024.xlsx", "2024-01-01")]
    with pytest.raises(ValueError, match=r"mid-2022.*sapelsoasyoa20192022\.xlsx.*2024-11-25.*sapelsoasyoa20222024\.xlsx.*2024-01-01"):
        pop.neighbourhoods(books, areas=SMALL)


def test_a_stale_series_error_lists_the_matched_files():
    with pytest.raises(ValueError, match=r"newest year 2024.*sapelsoasyoa20112014\.xlsx.*sapelsoasyoa20222024\.xlsx"):
        pop.neighbourhoods(_all(), areas=SMALL, released="2026-12-01")


def test_downloaded_workbooks_are_deleted_when_the_load_fails(monkeypatch, tmp_path):
    dates = {pop.LA_DATASET: "2026-10-01", pop.LSOA_DATASET: "2026-12-01"}  # a release whose workbook is not listed
    monkeypatch.setattr(pop.ons, "release_date", lambda path: dates[path])
    monkeypatch.setattr(pop, "local_authority_file", lambda: (f"{ons.BASE}/file?uri={pop.LA_DATASET}/mid2025/mye25tablesuk.xlsx", 2025))
    monkeypatch.setattr(pop.ons, "editions_with_file", lambda path, *, file: [
        (f"{pop.LSOA_DATASET}/x", n, RELEASED[n]) for n in WORKBOOKS])
    monkeypatch.setattr(pop.time, "sleep", lambda s: None)

    def download(url, target, **kwargs):
        name = url.rsplit("/", 1)[-1]
        shutil.copy(MYE4 if name == "mye25tablesuk.xlsx" else WORKBOOKS[name], target)
        return target

    monkeypatch.setattr(pop.http, "download", download)
    monkeypatch.setattr(pop, "AREAS", SMALL)
    with pytest.raises(ValueError, match="newest year 2024"):
        pop.load(FakeWarehouse(), tmp_path)
    assert not [p for p in tmp_path.iterdir() if p.name.startswith("sapelsoasyoa")]


def test_sheet_years_come_from_sheet_names_and_an_odd_name_raises():
    names = ["Cover sheet", "Contents", "Notes", "Related publications",
             "Mid-2022 LSOA 2021", "Mid-2023 LSOA 2021", "Mid-2024 LSOA 2021"]
    assert pop.sheet_years(names, file_name="sapelsoasyoa20222024.xlsx") == {
        2022: "Mid-2022 LSOA 2021", 2023: "Mid-2023 LSOA 2021", 2024: "Mid-2024 LSOA 2021"}
    for odd in ("Mid-2024 LSOA 2011", "Mid 2024 LSOA 2021", "Mid-2024 LSOA 2021 (revised)", "LSOA 2021 mid-2024"):
        with pytest.raises(ValueError, match="sheet name"):
            pop.sheet_years([*names[:-1], odd], file_name="sapelsoasyoa20222024.xlsx")


def test_sheet_years_must_be_the_years_in_the_file_name():
    names = ["Cover sheet", "Mid-2022 LSOA 2021", "Mid-2023 LSOA 2021"]
    with pytest.raises(ValueError, match="2022 to 2024.*2022, 2023"):
        pop.sheet_years(names, file_name="sapelsoasyoa20222024.xlsx")


def test_a_sheet_whose_title_names_another_year_raises(tmp_path):
    def retitle(book):
        book["Mid-2023 LSOA 2021"]["A1"] = "Estimates by single year of age and sex for 2021 Lower layer Super Output Areas, mid-2022"

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], retitle, "sapelsoasyoa20222024.xlsx")
    with pytest.raises(ValueError, match=r"Mid-2023 LSOA 2021: A1 .*mid-2023"):
        pop.neighbourhoods([(book, book.name, "2025-11-07")], areas=SMALL)


def test_both_lad_header_spellings_pass(tmp_path):
    older = load_workbook(WORKBOOKS["sapelsoasyoa20192022.xlsx"])["Mid-2019 LSOA 2021"]
    newer = load_workbook(WORKBOOKS["sapelsoasyoa20222024.xlsx"])["Mid-2024 LSOA 2021"]
    assert (older["A4"].value, older["B4"].value) == ("LAD 2021 Code", "LAD 2021 Name")
    assert (newer["A4"].value, newer["B4"].value) == ("LAD 2023 Code", "LAD 2023 Name")
    assert len(pop.neighbourhoods(_all(["sapelsoasyoa20192022.xlsx"]), areas=SMALL)) == 4 * 10
    assert len(pop.neighbourhoods(_all(["sapelsoasyoa20222024.xlsx"]), areas=SMALL)) == 3 * 10

    def relabel(year):
        def change(book):
            for sheet in book.worksheets:
                if sheet.title.startswith("Mid-"):
                    sheet["A4"], sheet["B4"] = f"LAD {year} Code", f"LAD {year} Name"
        return change

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], relabel(2025), "sapelsoasyoa20222024.xlsx")
    assert len(pop.neighbourhoods([(book, book.name, "2025-11-07")], areas=SMALL)) == 3 * 10


def test_the_two_code_layout_loads_the_older_boundaries_code(tmp_path):
    def two_codes(book):
        for sheet in book.worksheets:
            if sheet.title.startswith("Mid-"):
                sheet.insert_cols(1)
                sheet["A1"], sheet["B1"] = sheet["B1"].value, None
                sheet["A4"], sheet["B4"], sheet["C4"] = "LAD 2025 Code", "LAD 2023 Code", "LAD Name"
                for row in range(5, sheet.max_row + 1):
                    if sheet.cell(row, 2).value:
                        sheet.cell(row, 1).value = "E08000038"

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], two_codes, "sapelsoasyoa20222024.xlsx")
    rows = pop.neighbourhoods([(book, book.name, "2026-12-01")], areas=SMALL)
    plain = pop.neighbourhoods(_all(["sapelsoasyoa20222024.xlsx"]), areas=SMALL)
    assert [r[:5] for r in rows] == [r[:5] for r in plain]


def test_the_two_code_layout_needs_the_authority_name_column(tmp_path):
    def two_codes(book):
        sheet = book["Mid-2022 LSOA 2021"]
        sheet.insert_cols(1)
        sheet["A1"], sheet["B1"] = sheet["B1"].value, None
        sheet["A4"], sheet["B4"], sheet["C4"] = "LAD 2025 Code", "LAD 2023 Code", "LAD 2023 Name"

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], two_codes, "sapelsoasyoa20222024.xlsx")
    with pytest.raises(ValueError, match=r"Mid-2022 LSOA 2021: expected 'LAD Name' at C4"):
        pop.neighbourhoods([(book, book.name, "2026-12-01")], areas=SMALL)


@pytest.mark.parametrize("cell, text, message", [
    ("A4", "LAD Code", r"Mid-2022 LSOA 2021: expected a header like 'LAD 2023 Code' at A4, found 'LAD Code'"),
    ("B4", "LAD 2021 Name", r"Mid-2022 LSOA 2021: B4 is 'LAD 2021 Name' but A4 is 'LAD 2023 Code'"),
    ("C4", "LSOA 2011 Code", r"Mid-2022 LSOA 2021: expected 'LSOA 2021 Code' at C4"),
    ("D4", "LSOA name", r"Mid-2022 LSOA 2021: expected 'LSOA 2021 Name' at D4"),
    ("E4", "F0", r"Mid-2022 LSOA 2021: expected 'Total' at E4"),
])
def test_a_moved_neighbourhood_header_raises_naming_the_sheet_and_cell(tmp_path, cell, text, message):
    def change(book):
        book["Mid-2022 LSOA 2021"][cell] = text

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], change, "sapelsoasyoa20222024.xlsx")
    with pytest.raises(ValueError, match=message):
        pop.neighbourhoods([(book, book.name, "2025-11-07")], areas=SMALL)


def test_a_total_that_is_not_a_whole_number_raises(tmp_path):
    def change(book):
        book["Mid-2023 LSOA 2021"]["E5"] = 1925.5

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], change, "sapelsoasyoa20222024.xlsx")
    with pytest.raises(ValueError, match=r"Mid-2023 LSOA 2021 E5.*1925.5"):
        pop.neighbourhoods([(book, book.name, "2025-11-07")], areas=SMALL)


def test_each_year_has_the_2021_neighbourhood_set(tmp_path):
    assert pop.AREAS == checks.LSOA_2021
    with pytest.raises(ValueError, match=r"Mid-2022 LSOA 2021.*E01: 8 distinct codes, expected 33755"):
        pop.neighbourhoods(_all(["sapelsoasyoa20222024.xlsx"]))

    def drop_one(book):
        book["Mid-2023 LSOA 2021"].delete_rows(14)  # the last Welsh neighbourhood

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], drop_one, "sapelsoasyoa20222024.xlsx")
    with pytest.raises(ValueError, match=r"Mid-2023 LSOA 2021.*W01: 1 distinct codes, expected 2"):
        pop.neighbourhoods([(book, book.name, "2025-11-07")], areas=SMALL)


def test_a_repeated_neighbourhood_in_one_year_raises(tmp_path):
    def repeat(book):
        sheet = book["Mid-2024 LSOA 2021"]
        sheet["C6"] = sheet["C5"].value

    book = _spoilt(tmp_path, WORKBOOKS["sapelsoasyoa20222024.xlsx"], repeat, "sapelsoasyoa20222024.xlsx")
    with pytest.raises(ValueError, match="E01011949"):
        pop.neighbourhoods([(book, book.name, "2025-11-07")], areas=SMALL)


def test_the_neighbourhood_years_run_from_2011_without_gaps():
    rows = pop.neighbourhoods(_all(), areas=SMALL, released=LSOA_LANDING_RELEASED)
    assert sorted({int(r[3]) for r in rows}) == list(range(2011, 2025))
    with pytest.raises(ValueError, match="gap in the years between 2018 and 2022"):
        pop.neighbourhoods(_all(["sapelsoasyoa20112014.xlsx", "sapelsoasyoa20152018.xlsx", "sapelsoasyoa20222024.xlsx"]),
                           areas=SMALL, released=LSOA_LANDING_RELEASED)


def test_an_old_series_under_a_new_release_date_raises():
    """When the 1 December 2026 edition is out, mid-2024 as the newest year means its workbook was not found."""
    with pytest.raises(ValueError, match="newest year 2024 .* 2026-12-01"):
        pop.neighbourhoods(_all(), areas=SMALL, released="2026-12-01")
    assert pop.newest_allowed_year("2024-03-19") == 2022  # mid-2021 and mid-2022 came out in March 2024
    assert pop.newest_allowed_year("2025-11-07") == 2024
    assert pop.newest_allowed_year("2026-12-01") == 2025


def test_edition_is_both_release_dates(monkeypatch):
    dates = {pop.LA_DATASET: "2026-10-01", pop.LSOA_DATASET: "2025-11-07"}
    monkeypatch.setattr(pop.ons, "release_date", lambda path: dates[path])
    assert pop.edition() == "2026-10-01, 2025-11-07"
