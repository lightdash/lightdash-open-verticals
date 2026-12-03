import csv
import io
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from loaders.sources import police_crime as police
from tests.loaders.fakes import FakeWarehouse

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "police"
# Cut-downs of four real street files from the September 2026 archive (UTF-8, CRLF, as published): for each, the
# first placed row of every crime type it holds, its first rows with no location, and the next row that repeats
# a kept neighbourhood and crime type. Dyfed-Powys (Welsh) September 2026 has 18 rows (its first row is in
# Birmingham), British Transport Police January 2025 has 15 (13 crime types) and West Yorkshire October 2023 has
# 18. Northern Ireland September 2026 is its first 3 rows.
WELSH = SAMPLES / "2026-09-dyfed-powys-street.csv"
BTP = SAMPLES / "2025-01-btp-street.csv"
TERRITORIAL = SAMPLES / "2023-10-west-yorkshire-street.csv"
NI = SAMPLES / "2026-09-northern-ireland-street.csv"
MEMBERS = {
    "2026-09/2026-09-dyfed-powys-street.csv": WELSH,
    "2025-01/2025-01-btp-street.csv": BTP,
    "2023-10/2023-10-west-yorkshire-street.csv": TERRITORIAL,
    "2026-09/2026-09-northern-ireland-street.csv": NI,
}
LATEST = "https://data.police.uk/data/archive/latest.zip"
DATED = "https://policeuk-data.s3.amazonaws.com/archive/2026-09.zip"


def _text(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def _published(path: Path) -> list[list[str]]:
    return list(csv.reader(io.StringIO(_text(path), newline="")))[1:]


def _count(path: Path, month: str, slug: str, text: str | None = None) -> Counter:
    return police.count_street_file(io.StringIO(text if text is not None else _text(path), newline=""),
                                    month=month, force_slug=slug)


def _zip(path: Path, members: dict[str, Path | str]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for folder in sorted({name.split("/")[0] for name in members}):
            archive.writestr(f"{folder}/", "")
        for name, source in members.items():
            archive.writestr(name, source.read_bytes() if isinstance(source, Path) else source)
    return path


@pytest.fixture
def archive(monkeypatch, tmp_path):
    """Serve a zip of the fixtures as the latest archive; returns the members dict to edit before `load`."""
    members: dict[str, Path | str] = dict(MEMBERS)
    members["2026-09/2026-09-dyfed-powys-outcomes.csv"] = "Crime ID,Month\r\n"
    fetched, windows = [], []

    def download(url, target, **kwargs):
        fetched.append(url)
        return _zip(target, members)

    monkeypatch.setattr(police.http, "final_url", lambda url: DATED if url == LATEST else url)
    monkeypatch.setattr(police.http, "download", download)
    monkeypatch.setattr(police, "check_window", lambda months, *, edition: windows.append((sorted(months), edition)))
    return members, fetched, windows


def _by_slug(rows, slug):
    return [r for r in rows if r[1] == slug]


def test_edition_is_the_month_in_the_redirect(monkeypatch):
    monkeypatch.setattr(police.http, "final_url", lambda url: DATED if url == LATEST else url)
    assert police.edition() == "2026-09"
    monkeypatch.setattr(police.http, "final_url", lambda url: "https://policeuk-data.s3.amazonaws.com/archive/latest.zip")
    with pytest.raises(ValueError, match="no YYYY-MM"):
        police.edition()


def test_header_and_crime_types():
    for path in MEMBERS.values():
        assert list(csv.reader(io.StringIO(_text(path), newline="")))[0] == police.STREET_HEADER
    assert police.CRIME_TYPES == {
        "Anti-social behaviour", "Bicycle theft", "Burglary", "Criminal damage and arson", "Drugs", "Other crime",
        "Other theft", "Possession of weapons", "Public order", "Robbery", "Shoplifting", "Theft from the person",
        "Vehicle crime", "Violence and sexual offences",
    }
    assert police.WINDOW_MONTHS == 36


def test_counts_by_neighbourhood_and_type():
    counts = _count(WELSH, "2026-09", "dyfed-powys")
    published = _published(WELSH)
    assert sum(counts.values()) == len(published) == 18
    assert counts == Counter((r[7], r[9]) for r in published)
    # Two Birmingham violence rows and two Carmarthenshire 003A "Other crime" rows are each counted together.
    assert counts[("E01009518", "Violence and sexual offences")] == 2
    assert counts[("W01000646", "Other crime")] == 2
    assert counts[("W01000685", "Other theft")] == 1
    territorial = _count(TERRITORIAL, "2023-10", "west-yorkshire")
    assert sum(territorial.values()) == 18 and len({t for _, t in territorial}) == 14


def test_rows_with_no_neighbourhood_are_kept_under_an_empty_code():
    counts = _count(WELSH, "2026-09", "dyfed-powys")
    assert counts[("", "Burglary")] == 1
    assert counts[("", "Criminal damage and arson")] == 1
    btp = _count(BTP, "2025-01", "btp")
    assert sum(n for (code, _), n in btp.items() if code == "") == 2
    assert sum(btp.values()) == 15


def test_month_in_a_file_must_match_its_folder():
    with pytest.raises(ValueError, match=r"2026-08/2026-08-dyfed-powys-street.csv line 2: Month '2026-09', expected '2026-08'"):
        _count(WELSH, "2026-08", "dyfed-powys")
    with pytest.raises(ValueError, match=r"folder 2026-08 but file 2026-09"):
        police.street_member("2026-08/2026-09-dyfed-powys-street.csv")


def test_a_new_crime_type_raises():
    text = _text(WELSH).replace(",Robbery,", ",Fraud,", 1)
    with pytest.raises(ValueError, match=r"dyfed-powys-street.csv line 17: new crime type 'Fraud'"):
        _count(WELSH, "2026-09", "dyfed-powys", text)


def test_an_unknown_force_raises():
    known = police.known_forces()
    assert len(known) == 43 and "greater-manchester" in known and "btp" not in known
    police.check_forces({"dyfed-powys", "btp", "northern-ireland"}, known)
    with pytest.raises(ValueError, match=r"forces not in the police force areas seed: \['police-scotland'\]"):
        police.check_forces({"dyfed-powys", "police-scotland"}, known)


def test_northern_ireland_is_skipped(archive, tmp_path):
    client = FakeWarehouse()
    police.load(client, tmp_path)
    for table in ("police_crime", "police_force_months"):
        assert _by_slug(client.tables[table], "northern-ireland") == []
    assert {r[1] for r in client.tables["police_force_months"]} == {"btp", "dyfed-powys", "west-yorkshire"}


def test_window_is_36_consecutive_months():
    months = [f"{y}-{m:02d}" for y in (2023, 2024, 2025, 2026) for m in range(1, 13)]
    window = months[9:45]
    assert window[0] == "2023-10" and window[-1] == "2026-09"
    police.check_window(set(window), edition="2026-09")
    with pytest.raises(ValueError, match="holds 35 months"):
        police.check_window(set(window[1:]), edition="2026-09")
    with pytest.raises(ValueError, match="gap in the months between 2024-12 and 2025-02"):
        police.check_window(set(months[9:46]) - {"2025-01"}, edition="2026-10")
    with pytest.raises(ValueError, match="newest month 2026-08 but the archive is 2026-09"):
        police.check_window(set(months[8:44]), edition="2026-09")


def test_force_months_lists_only_files_present(archive, tmp_path):
    members, fetched, windows = archive
    client = FakeWarehouse()
    assert police.load(client, tmp_path) == {"police_crime": 45, "police_force_months": 3}
    assert fetched == [DATED]
    assert windows == [(["2023-10", "2025-01", "2026-09"], "2026-09")]
    assert client.tables["police_force_months"] == [
        ["2023-10-01", "west-yorkshire", "18"],
        ["2025-01-01", "btp", "15"],
        ["2026-09-01", "dyfed-powys", "18"],
    ]
    crime = client.tables["police_crime"]
    assert all(len(r) == 5 for r in crime)
    welsh = {(r[2], r[3]): int(r[4]) for r in _by_slug(crime, "dyfed-powys")}
    assert welsh == dict(_count(WELSH, "2026-09", "dyfed-powys"))
    assert {r[0] for r in _by_slug(crime, "dyfed-powys")} == {"2026-09-01"}
    # Each force and month's crimes add up to its street rows.
    for month, slug, rows in client.tables["police_force_months"]:
        assert sum(int(r[4]) for r in crime if r[0] == month and r[1] == slug) == int(rows)
    # A force with no file for a month gets no row, not a zero.
    del members["2025-01/2025-01-btp-street.csv"]
    client = FakeWarehouse()
    police.load(client, tmp_path / "again")
    assert [r[1] for r in client.tables["police_force_months"]] == ["west-yorkshire", "dyfed-powys"]
    assert _by_slug(client.tables["police_crime"], "btp") == []


def test_header_change_raises_naming_the_member(archive, tmp_path):
    members, _, _ = archive
    members["2025-01/2025-01-btp-street.csv"] = _text(BTP).replace("LSOA code,LSOA name", "LSOA21 code,LSOA name", 1)
    with pytest.raises(ValueError, match=r"2025-01/2025-01-btp-street.csv: header differs at position 8: found 'LSOA21 code'"):
        police.load(FakeWarehouse(), tmp_path)


def test_an_unexpected_member_raises():
    assert police.street_member("2026-09/2026-09-btp-street.csv") == ("2026-09", "btp")
    assert police.street_member("2026-09/2026-09-btp-outcomes.csv") is None
    assert police.street_member("2026-09/") is None
    with pytest.raises(ValueError, match=r"unexpected member 'README.txt'"):
        police.street_member("README.txt")


def test_a_row_of_the_wrong_width_raises():
    text = _text(WELSH).replace("Under investigation,\r\n", "Under investigation\r\n", 1)
    with pytest.raises(ValueError, match=r"line 2: 11 cells, the header has 12"):
        _count(WELSH, "2026-09", "dyfed-powys", text)
