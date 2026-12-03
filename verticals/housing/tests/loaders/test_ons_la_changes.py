import csv
import zipfile
from pathlib import Path

import pytest

from loaders.sources import ons_la_changes as chd
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "chd_changes_sample.csv"


def _item(title, item_id, kind="CSV Collection", modified=0):
    return {"id": item_id, "title": title, "type": kind, "modified": modified}


def _rows(text=None):
    return chd.read_changes((text if text is not None else FIXTURE.read_text()).splitlines(keepends=True))[0]


def test_picks_newest_item_from_search_response():
    results = [
        _item("Code History Database (December 2025) for the UK", "dec"),
        _item("Code History Database (June 2026) for the UK", "jun"),
        _item("Code History Database (December 2014) for the UK", "old"),
        _item("Code History Database (June 2026) User Guide", "guide", kind="PDF"),
    ]
    assert chd.pick_latest(results) == ("jun", "June 2026")


def test_v2_title_is_understood_and_wins_a_tie_by_modified_date():
    results = [
        _item("Code History Database (December 2020) for the UK", "v1", modified=1),
        _item("Code History Database (December 2020) for the UK (V2)", "v2", modified=2),
    ]
    assert chd.pick_latest(results) == ("v2", "December 2020")


def test_no_matching_item_raises():
    with pytest.raises(LookupError, match="no Code History Database download found"):
        chd.pick_latest([_item("Something else (June 2026)", "x")])


def test_a_chain_of_two_changes_is_two_rows():
    rows = _rows()
    assert ["E07000190", "Taunton Deane", "E07000246", "Somerset West and Taunton", "2019-04-01"] in rows
    assert ["E07000246", "Somerset West and Taunton", "E06000066", "Somerset", "2023-04-01"] in rows


def test_only_local_authority_districts_are_kept():
    assert not any(row[2].startswith("E05") for row in _rows())


def test_same_code_and_blank_code_rows_are_dropped():
    rows = _rows()
    assert all(old != new for old, _, new, _, _ in rows)
    assert not any(row[0] == "" or row[2] == "" for row in rows)
    # 00PF has a re-coding (2009) and a later name change on the same pair: one copy stays, the re-coding.
    assert [row for row in rows if row[0] == "00PF"] == [
        ["00PF", "Rhondda, Cynon, Taff", "W06000016", "Rhondda Cynon Taf", "2009-01-01"]]


def test_a_boundary_tweak_with_a_new_code_is_kept():
    assert ["E08000020", "Gateshead", "E08000037", "Gateshead", "2013-04-01"] in _rows()


def test_a_split_keeps_one_row_per_new_code():
    rows = [row for row in _rows() if row[0] in ("E08000016", "E08000020")]
    assert sorted((row[0], row[2]) for row in rows) == [
        ("E08000016", "E08000039"), ("E08000020", "E06000057"), ("E08000020", "E08000037")]


def test_missing_date_becomes_empty_not_a_default():
    text = FIXTURE.read_text().replace("01/04/2019 00:00,E06,2019", ",E06,2019", 1)
    assert any(row[4] == "" for row in _rows(text))


def test_bad_date_raises_naming_the_row():
    text = FIXTURE.read_text().replace("01/04/2019 00:00,E06,2019", "2019-04-01,E06,2019", 1)
    with pytest.raises(ValueError, match="OPER_DATE.*2019-04-01.*E06000058"):
        _rows(text)


def test_moved_header_raises_naming_the_column():
    text = FIXTURE.read_text().replace("GEOGCD_P", "PREV_CD", 1)
    with pytest.raises(ValueError, match="GEOGCD_P"):
        _rows(text)


def test_row_wider_than_header_raises_naming_the_line():
    lines = FIXTURE.read_text().splitlines(keepends=True)
    lines[3] = lines[3].rstrip("\r\n") + ",surprise\n"
    with pytest.raises(ValueError, match="line 4"):
        _rows("".join(lines))


def test_repeated_old_and_new_code_raises_naming_the_first_repeat():
    lines = FIXTURE.read_text().splitlines(keepends=True)
    row = next(line for line in lines if line.startswith("E06000059"))
    with pytest.raises(ValueError, match="E07000049.*E06000059"):
        _rows("".join(lines + [row]))


def test_newest_change_covers_every_geography_not_just_districts():
    text = FIXTURE.read_text() + "E05000001,A ward,,E05000002,Old ward,,1/2026,Order,11/05/2026 00:00,E05,2026\n"
    assert chd.read_changes(text.splitlines(keepends=True))[1] == "2026-05-11"


def test_stale_file_raises_naming_both_dates():
    with pytest.raises(ValueError, match="2019-04-01.*June 2026"):
        chd.check_fresh("2019-04-01", "June 2026")


def test_fresh_file_passes():
    chd.check_fresh("2026-05-11", "June 2026")


def test_missing_expected_authority_raises():
    with pytest.raises(ValueError, match="E06000065"):
        chd.check_known_mergers([["E07000049", "East Dorset", "E06000059", "Dorset", "2019-04-01"]])


def test_names_with_a_stray_windows_byte_are_still_read():
    lines = [line.encode() for line in FIXTURE.read_text().splitlines(keepends=True)]
    lines[5] = lines[5].replace(b"East Dorset", b"East\xa0Dorset")
    rows = chd.read_changes(chd.decode_lines(lines))[0]
    assert any(row[1] == "East\xa0Dorset" for row in rows)


def _archive(tmp_path, changes):
    archive = tmp_path / "in.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("Changes.csv", changes)
        z.writestr("ChangeHistory.csv", "ignored")
    return archive


def test_load_replaces_the_table(monkeypatch, tmp_path):
    archive = _archive(tmp_path, FIXTURE.read_bytes())
    monkeypatch.setattr(chd, "latest_item", lambda: ("jun", "June 2026"))
    monkeypatch.setattr(chd, "check_known_mergers", lambda rows: None)
    monkeypatch.setattr(chd, "check_fresh", lambda newest, label: None)
    monkeypatch.setattr(chd.http, "download", lambda url, target, **kw: Path(target).write_bytes(archive.read_bytes()) and target)
    wh = FakeWarehouse()
    assert chd.load(wh, tmp_path) == {"local_authority_changes": 11}
    assert ["E06000028", "Bournemouth", "E06000058", "Bournemouth, Christchurch and Poole", "2019-04-01"] in wh.tables["local_authority_changes"]


def test_zip_without_changes_file_raises(monkeypatch, tmp_path):
    archive = tmp_path / "in.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("Other.csv", "x")
    monkeypatch.setattr(chd, "latest_item", lambda: ("jun", "June 2026"))
    monkeypatch.setattr(chd.http, "download", lambda url, target, **kw: Path(target).write_bytes(archive.read_bytes()) and target)
    with pytest.raises(LookupError, match="Changes.csv"):
        chd.load(FakeWarehouse(), tmp_path)


NAME_CHANGE = "E07000999,New Name,,E07000998,Old Name,,6001/2024,Name Change,01/04/2024 00:00,E07,2024\n"


def test_name_change_with_a_different_code_is_kept():
    rows = _rows(FIXTURE.read_text() + NAME_CHANGE)
    assert ["E07000998", "Old Name", "E07000999", "New Name", "2024-04-01"] in rows


@pytest.mark.parametrize("name_change_first", [True, False])
def test_duplicate_pair_keeps_the_row_that_is_not_a_name_change(name_change_first):
    lines = FIXTURE.read_text().splitlines(keepends=True)
    real = "E07000999,New Name,,E07000998,Old Name,,1/2020,An Order,01/04/2020 00:00,E07,2020\n"
    extra = [NAME_CHANGE, real] if name_change_first else [real, NAME_CHANGE]
    rows = _rows("".join(lines + extra))
    assert [r for r in rows if r[0] == "E07000998"] == [["E07000998", "Old Name", "E07000999", "New Name", "2020-04-01"]]


def test_blank_successor_for_a_district_code_raises_naming_it():
    row = "," + ",,E07000049,East Dorset,,957/2019,An Order,01/04/2020 00:00,E06,2020\n"
    with pytest.raises(ValueError, match="E07000049"):
        _rows(FIXTURE.read_text() + row)


def test_blank_successor_for_a_county_is_dropped_quietly():
    # The fixture already holds the real Buckinghamshire county row (E10000002, no successor).
    assert not any(row[0] == "E10000002" for row in _rows())


def _mergers(**counts):
    base = {"E06000059": 5, "E06000060": 4, "E06000061": 4, "E06000062": 3,
            "E06000063": 3, "E06000064": 3, "E06000065": 7, "E06000066": 4}
    base.update(counts)
    return [[f"E07{i:06d}", "x", new, "y", "2020-04-01"] for new, n in base.items() for i in range(n)]


def test_known_mergers_pass_with_full_counts():
    chd.check_known_mergers(_mergers())


def test_losing_most_of_a_merger_raises_naming_it():
    with pytest.raises(ValueError, match=r"E06000065.*3 of 7"):
        chd.check_known_mergers(_mergers(E06000065=3))


def test_cycle_raises_naming_a_code():
    rows = [["A", "a", "B", "b", "2020-04-01"], ["B", "b", "C", "c", "2021-04-01"], ["C", "c", "A", "a", "2022-04-01"]]
    with pytest.raises(ValueError, match="cycle.*[ABC]"):
        chd.check_no_cycles(rows)


def test_chain_and_split_are_not_cycles():
    chd.check_no_cycles(_rows())


def test_file_with_no_dates_raises():
    lines = FIXTURE.read_text().splitlines(keepends=True)[:1]
    with pytest.raises(ValueError, match="no dates found in Changes.csv"):
        chd.read_changes(lines)


def test_item_with_an_unparsable_date_is_skipped():
    results = [_item("Code History Database (Smarch 2026) for the UK", "bad"),
               _item("Code History Database (June 2026) for the UK", "jun")]
    assert chd.pick_latest(results) == ("jun", "June 2026")


def _patched_load(monkeypatch, tmp_path, changes, edition):
    archive = _archive(tmp_path, changes)
    monkeypatch.setattr(chd, "latest_item", lambda: ("x", edition))
    monkeypatch.setattr(chd.http, "download", lambda url, target, **kw: Path(target).write_bytes(archive.read_bytes()) and target)
    wh = FakeWarehouse()
    return wh


def test_load_refuses_a_file_without_the_mergers_and_replaces_nothing(monkeypatch, tmp_path):
    wh = _patched_load(monkeypatch, tmp_path, FIXTURE.read_bytes(), "April 2025")
    with pytest.raises(ValueError, match="E06000065"):
        chd.load(wh, tmp_path)
    assert wh.tables == {}


def test_load_refuses_a_stale_file_and_replaces_nothing(monkeypatch, tmp_path):
    wh = _patched_load(monkeypatch, tmp_path, FIXTURE.read_bytes(), "June 2026")
    with pytest.raises(ValueError, match="2025-04-01.*June 2026"):
        chd.load(wh, tmp_path)
    assert wh.tables == {}


def test_load_refuses_a_cycle_and_replaces_nothing(monkeypatch, tmp_path):
    loop = ("E06000058,A,,E06000059,B,,1/2020,An Order,01/04/2020 00:00,E06,2020\n"
            "E06000059,B,,E06000058,A,,1/2021,An Order,01/04/2021 00:00,E06,2021\n")
    wh = _patched_load(monkeypatch, tmp_path, FIXTURE.read_bytes() + loop.encode(), "April 2025")
    monkeypatch.setattr(chd, "check_known_mergers", lambda rows: None)
    with pytest.raises(ValueError, match="cycle"):
        chd.load(wh, tmp_path)
    assert wh.tables == {}
