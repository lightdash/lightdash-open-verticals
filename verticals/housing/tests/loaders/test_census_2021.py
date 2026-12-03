import csv
import io
import zipfile
from pathlib import Path

import pytest

from loaders import checks
from loaders.sources import census_2021 as census
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "census"
# Each fixture is the real LSOA file's header and 20 real rows: the first 18 English and the first 2 Welsh.
SMALL = {"E01": 18, "W01": 2}


def _text(table_id: str) -> str:
    return (SAMPLES / f"census2021-{table_id.lower()}-lsoa_sample.csv").read_text(encoding="utf-8")


def _rows(table_id: str, text: str | None = None, areas=SMALL) -> list[list[str]]:
    return list(census.long_rows(table_id, io.StringIO(text if text is not None else _text(table_id)), areas=areas))


def test_five_tables_with_their_nomis_zip_urls():
    assert list(census.TABLES) == ["TS054", "TS003", "TS007A", "TS063", "TS050"]
    assert census.TABLES["TS007A"].url == "https://www.nomisweb.co.uk/output/census/2021/census2021-ts007a.zip"
    assert all(t.url == f"https://www.nomisweb.co.uk/output/census/2021/census2021-{i.lower()}.zip" for i, t in census.TABLES.items())


def test_expected_headers_are_the_published_ones():
    for table_id, table in census.TABLES.items():
        published = next(csv.reader(io.StringIO(_text(table_id))))
        assert list(table.header) == published, table_id
    assert sum(len(t.header) - 3 for t in census.TABLES.values()) == 69


def test_default_area_counts_are_the_2021_neighbourhoods():
    assert census.AREAS == checks.LSOA_2021
    assert sum(census.AREAS.values()) == 35_672


def test_tenure_gives_one_long_row_per_neighbourhood_and_category():
    rows = _rows("TS054")
    assert len(rows) == 20 * 13
    assert rows[:3] == [
        ["TS054", "E01000001", "City of London 001A", "Tenure of household: Total: All households", "837"],
        ["TS054", "E01000001", "City of London 001A", "Tenure of household: Owned", "481"],
        ["TS054", "E01000001", "City of London 001A", "Tenure of household: Owned: Owns outright", "337"],
    ]
    assert ["TS054", "W01000004", "Isle of Anglesey 001B", "Tenure of household: Lives rent free", "0"] in rows


def test_every_table_gives_header_columns_times_rows():
    for table_id, table in census.TABLES.items():
        rows = _rows(table_id)
        assert len(rows) == 20 * (len(table.header) - 3), table_id
        assert {r[0] for r in rows} == {table_id}
        assert {r[1][:3] for r in rows} == {"E01", "W01"}


def test_household_composition_loses_its_measures_suffix_and_nothing_else():
    rows = _rows("TS003")
    first = [r for r in rows if r[1] == "E01011954"]
    assert first[0] == ["TS003", "E01011954", "Hartlepool 001A", "Household composition: Total", "965"]
    assert first[-1][3] == "Household composition: Other household types: Other, including all full-time students and all aged 66 years and over"
    assert not any("measures" in r[3] for r in rows)


def test_other_tables_keep_the_header_text_as_published():
    rows = _rows("TS063")
    assert rows[1][3] == "Occupation (current): 1. Managers, directors and senior officials"
    assert {r[3] for r in _rows("TS007A")} == {h for h in census.TABLES["TS007A"].header[3:]}


def test_parent_and_child_categories_both_appear_and_nothing_is_summed():
    rows = {r[3]: r[4] for r in _rows("TS054") if r[1] == "E01000001"}
    assert rows["Tenure of household: Owned"] == "481"
    assert rows["Tenure of household: Owned: Owns outright"] == "337"
    assert rows["Tenure of household: Owned: Owns with a mortgage or loan"] == "144"
    assert len(rows) == 13


def test_an_altered_header_cell_raises_naming_the_table_and_column():
    text = _text("TS050").replace("Number of bedrooms: 2 bedrooms", "Number of bedrooms: Two bedrooms", 1)
    with pytest.raises(ValueError, match=r"TS050.*position 6.*Number of bedrooms: Two bedrooms"):
        _rows("TS050", text)


def test_an_added_column_raises():
    lines = _text("TS050").splitlines()
    text = "\n".join([lines[0] + ",Number of bedrooms: 5 or more bedrooms"] + [l + ",0" for l in lines[1:]]) + "\n"
    with pytest.raises(ValueError, match=r"TS050.*position 9"):
        _rows("TS050", text)


def test_a_file_one_neighbourhood_short_raises():
    lines = _text("TS054").splitlines(keepends=True)
    with pytest.raises(ValueError, match=r"TS054.*E01: 17 distinct codes, expected 18"):
        _rows("TS054", "".join(lines[:-3] + lines[-2:]))


def test_the_full_file_must_hold_every_2021_neighbourhood():
    # The real file has 35,672 rows; a file with 35,671 must not load.
    short = {"E01": 33_755, "W01": 1_917}
    with pytest.raises(ValueError, match=r"E01: 18 distinct codes, expected 33755"):
        _rows("TS054", areas=short)


def test_a_repeated_neighbourhood_raises():
    lines = _text("TS054").splitlines(keepends=True)
    with pytest.raises(ValueError, match="repeated"):
        _rows("TS054", "".join(lines + lines[1:2]))


def test_a_value_that_is_not_a_whole_number_raises():
    text = _text("TS050").replace("E01000001,838,", "E01000001,838.5,", 1)
    with pytest.raises(ValueError, match=r"TS050.*'838.5'"):
        _rows("TS050", text)


def test_a_row_for_another_census_year_raises():
    text = _text("TS050").replace("2021,City of London 001A", "2011,City of London 001A", 1)
    with pytest.raises(ValueError, match=r"TS050.*2011"):
        _rows("TS050", text)


def test_edition_is_the_census_year():
    assert census.edition() == "2021"


def _zip(table_id: str, target: Path, text: str | None = None) -> Path:
    with zipfile.ZipFile(target, "w") as z:
        z.writestr(f"census2021-{table_id.lower()}-lsoa.csv", text if text is not None else _text(table_id))
        z.writestr(f"census2021-{table_id.lower()}-ltla.csv", "date,geography,geography code\n")
    return target


def test_load_writes_every_table_into_one_long_table(monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        table_id = next(i for i, t in census.TABLES.items() if t.url == url)
        fetched.append(table_id)
        return _zip(table_id, target)

    monkeypatch.setattr(census.http, "download", download)
    monkeypatch.setattr(census, "AREAS", SMALL)
    client = FakeWarehouse()
    loaded = census.load(client, tmp_path)
    assert fetched == list(census.TABLES)
    assert loaded == {"census_2021": 20 * 69}
    rows = client.tables["census_2021"]
    assert rows[0] == ["TS054", "E01000001", "City of London 001A", "Tenure of household: Total: All households", "837"]
    assert [name for name, _ in census.SCHEMA] == ["table_id", "lsoa_code", "lsoa_name", "category", "value"]
    assert dict(census.SCHEMA)["value"] == "INT64"


def test_load_replaces_nothing_when_a_later_table_is_wrong(monkeypatch, tmp_path):
    def download(url, target, **kwargs):
        table_id = next(i for i, t in census.TABLES.items() if t.url == url)
        text = _text(table_id).replace("4 or more bedrooms", "4 bedrooms or more") if table_id == "TS050" else None
        return _zip(table_id, target, text)

    monkeypatch.setattr(census.http, "download", download)
    monkeypatch.setattr(census, "AREAS", SMALL)
    client = FakeWarehouse()
    with pytest.raises(ValueError, match="TS050"):
        census.load(client, tmp_path)
    assert client.tables == {}


def test_load_raises_when_the_zip_has_no_neighbourhood_file(monkeypatch, tmp_path):
    def download(url, target, **kwargs):
        with zipfile.ZipFile(target, "w") as z:
            z.writestr("census2021-ts054-ltla.csv", "x\n")
        return target

    monkeypatch.setattr(census.http, "download", download)
    with pytest.raises(LookupError, match="census2021-ts054-lsoa.csv"):
        census.load(FakeWarehouse(), tmp_path)
