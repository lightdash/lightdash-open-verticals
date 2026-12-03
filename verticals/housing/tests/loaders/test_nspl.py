import csv
import io
import zipfile
from pathlib import Path

import pytest

from loaders.sources import nspl
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "nspl_sample.csv"


def _item(title, item_id, kind="CSV Collection"):
    return {"id": item_id, "title": title, "type": kind}


def test_picks_newest_item_from_search_response():
    results = [
        _item("National Statistics Postcode Lookup (May 2026)", "may"),
        _item("National Statistics Postcode Lookup (August 2026) User Guide", "guide"),
        _item("National Statistics Postcode Lookup (August 2026) for the United Kingdom (Hosted Table)",
              "table", kind="Feature Service"),
        _item("National Statistics Postcode Lookup (August 2026)", "aug"),
        _item("National Statistics Postcode Lookup (November 2025)", "nov"),
    ]
    assert nspl.pick_latest(results) == ("aug", "August 2026")


def test_no_matching_item_raises():
    with pytest.raises(LookupError, match="no National Statistics Postcode Lookup download found"):
        nspl.pick_latest([_item("Something else (August 2026)", "x")])


def test_header_years_are_removed_so_names_stay_stable():
    header = ["pcd7", "pcds", "doterm", "east1m", "oa21cd", "lad26cd", "rgn26cd", "ruc21ind", "lat", "lep21cd1"]
    assert nspl.normalise_header(header) == [
        "pcd7", "pcds", "doterm", "east1m", "oacd", "ladcd", "rgncd", "rucind", "lat", "lepcd1"]


def test_changed_census_vintage_raises():
    with pytest.raises(ValueError, match="lsoa21cd"):
        nspl.check_vintage(["pcds", "oa21cd", "lsoa31cd", "msoa21cd"])


def test_bt_postcodes_are_dropped(tmp_path):
    out = tmp_path / "out.csv"
    with FIXTURE.open(newline="") as source:
        columns = nspl.write_postcodes(source, out)
    rows = list(csv.reader(out.open(newline="")))
    assert len(rows) == 6  # 3 Scottish + 3 Oxford rows; header and 2 BT rows removed
    assert not any(row[0].startswith("BT") for row in rows)
    assert "ladcd" in columns and "lsoacd" in columns
    assert {len(row) for row in rows} == {len(columns)}


def test_names_file_becomes_code_and_name_pairs():
    text = "﻿LAD25CD,LAD25NM,LAD25NMW\r\nE06000001,Hartlepool,\r\nW06000015,Cardiff,Caerdydd\r\n"
    assert nspl.names_rows(text) == [("E06000001", "Hartlepool"), ("W06000015", "Cardiff")]


def test_load_writes_postcodes_and_names_tables(monkeypatch, tmp_path):
    archive = tmp_path / "nspl.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("Data/NSPL_AUG_2026_UK.csv", FIXTURE.read_text())
        z.writestr("Data/multi_csv/NSPL_AUG_2026_UK_OX.csv", "ignored")
        z.writestr("Documents/LAD Local Authority District names and codes UK as at 04_25.csv",
                   "﻿LAD25CD,LAD25NM,LAD25NMW\r\nE07000181,West Oxfordshire,\r\n")
        z.writestr("Documents/RGN Region names and codes EN as at 05_25.csv",
                   "﻿RGN25CD,RGN25NM,RGN25NMW\r\nE12000008,South East,De Ddwyrain\r\n")
        z.writestr("Documents/LSOA (2021) names and codes EW as at 12_21.csv",
                   "﻿LSOA21CD,LSOA21NM\r\nE01000001,City of London 001A\r\n")
        z.writestr("Documents/MSOA (2021) names and codes EW as at 12_21.csv",
                   "﻿MSOA21CD,MSOA21NM\r\nE02000001,City of London 001\r\n")
    monkeypatch.setattr(nspl, "latest_item", lambda: ("aug", "August 2026"))
    monkeypatch.setattr(nspl.http, "download", lambda url, target, **kw: Path(target).write_bytes(archive.read_bytes()) and target)
    wh = FakeWarehouse()
    assert nspl.load(wh, tmp_path) == {
        "nspl": 6, "local_authority_names": 1, "region_names": 1, "lsoa_names": 1, "msoa_names": 1}
    assert wh.tables["local_authority_names"] == [["E07000181", "West Oxfordshire"]]


def test_missing_names_file_fails_before_any_table_is_replaced(monkeypatch, tmp_path):
    archive = tmp_path / "nspl.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("Data/NSPL_AUG_2026_UK.csv", FIXTURE.read_text())
        z.writestr("Documents/LAD Local Authority District names and codes UK as at 04_25.csv",
                   "\ufeffLAD25CD,LAD25NM,LAD25NMW\r\nE07000181,West Oxfordshire,\r\n")
    monkeypatch.setattr(nspl, "latest_item", lambda: ("aug", "August 2026"))
    monkeypatch.setattr(nspl.http, "download", lambda url, target, **kw: Path(target).write_bytes(archive.read_bytes()) and target)
    wh = FakeWarehouse()
    with pytest.raises(LookupError, match="RGN Region names and codes"):
        nspl.load(wh, tmp_path)
    assert wh.tables == {}


def test_two_columns_collapsing_to_one_name_raises():
    with pytest.raises(ValueError, match="ladcd"):
        nspl.normalise_header(["lad25cd", "lad26cd"])
