import csv
import io
import shutil
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import schools_register as gias
from tests.loaders.fakes import FakeWarehouse

# The real header (135 columns) and 17 real rows of edubasealldata20261128.csv (cp1252, CRLF, as published):
# the first 12 rows, then the first open Welsh, academy, maintained and independent rows, the first with a curly
# apostrophe (byte 0x92), the first with the placeholder LSOA 999999999 and the first "Open, but proposed to
# close". HeadFirstName, HeadLastName, TelephoneNum and PropsName are blanked.
SAMPLE = Path(__file__).resolve().parents[1] / "fixtures" / "schools" / "edubasealldata_sample.csv"
TODAY = date(2026, 11, 28)


def _text() -> str:
    return SAMPLE.read_bytes().decode("cp1252")


def _rows(text: str | None = None) -> list[list[str]]:
    return list(gias.rows(io.StringIO(text if text is not None else _text(), newline="")))


def _published() -> list[list[str]]:
    return list(csv.reader(io.StringIO(_text(), newline="")))


def _write(table: list[list[str]]) -> str:
    buf = io.StringIO()
    csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\r\n").writerows(table)
    return buf.getvalue()


def test_fixture_has_no_personal_values():
    header, *body = _published()
    personal = [h for h in header if h.startswith("Head")] + ["TelephoneNum", "PropsName"]
    assert {"HeadTitle (name)", "HeadFirstName", "HeadLastName", "HeadPreferredJobTitle"} <= set(personal)
    for name in personal:
        i = header.index(name)
        assert all(row[i] == "" for row in body), name


@pytest.mark.parametrize("name", ["HeadTitle (name)", "HeadPreferredJobTitle", "HeadFirstName", "TelephoneNum"])
def test_keep_refuses_any_head_or_telephone_column(name):
    with pytest.raises(ValueError, match="head teacher or telephone"):
        gias.check_keep([*gias.KEEP, name])
    gias.check_keep(gias.KEEP)


def test_keep_lists_the_identity_size_and_place_columns():
    assert gias.KEEP[0] == "URN"
    assert len(gias.KEEP) == len(set(gias.KEEP)) == 54
    for dropped in ("Street", "Locality", "Address3", "Town", "HeadFirstName", "HeadLastName", "TelephoneNum"):
        assert dropped not in gias.KEEP
    for wanted in ("EstablishmentTypeGroup (name)", "NumberOfPupils", "Postcode", "Easting", "LSOA (code)", "UPRN"):
        assert wanted in gias.KEEP
    assert gias.COLUMNS[:3] == ["urn", "la_code", "la_name"]
    assert len(set(gias.COLUMNS)) == 54


def test_register_writes_only_listed_columns():
    rows = _rows()
    header = _published()[0]
    assert len(rows) == 17
    assert all(len(r) == len(gias.KEEP) for r in rows)
    assert not [c for c in gias.COLUMNS if "head" in c.lower() or "telephone" in c.lower()]
    assert not [c for c, _ in gias.SCHEMA if "head" in c.lower() or "telephone" in c.lower()]
    first = _published()[1]
    assert rows[0] == [first[header.index(k)] for k in gias.KEEP]


def test_register_reads_by_column_name():
    table = _published()
    a, b = table[0].index("URN"), table[0].index("LSOA (code)")
    for row in table:
        row[a], row[b] = row[b], row[a]
    swapped = _write(table)
    assert next(csv.reader(io.StringIO(swapped)))[0] == "LSOA (code)"
    assert _rows(swapped) == _rows()


def test_a_missing_kept_column_raises():
    text = _text().replace('"NumberOfPupils"', '"PupilCount"', 1)
    assert text != _text()
    with pytest.raises(ValueError, match="NumberOfPupils"):
        _rows(text)


def test_a_repeated_kept_column_raises():
    text = _text().replace('"NumberOfBoys"', '"NumberOfPupils"', 1)
    with pytest.raises(ValueError, match="NumberOfPupils"):
        _rows(text)


def test_a_short_row_raises():
    table = _published()
    table[3] = table[3][:-1]
    with pytest.raises(ValueError, match="134 cells"):
        _rows(_write(table))


def test_urn_is_unique():
    table = _published()
    with pytest.raises(ValueError, match="URN"):
        _rows(_write(table + [table[1]]))


def test_curly_apostrophe_survives(monkeypatch, tmp_path):
    raw = SAMPLE.read_bytes()
    assert b"St John\x92s CE Primary School" in raw

    def download(url, target, **kwargs):
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(gias.http, "download", download)
    monkeypatch.setattr(gias, "newest_date", lambda today=None: TODAY)
    client = FakeWarehouse()
    gias.load(client, tmp_path)
    names = [row[gias.KEEP.index("EstablishmentName")] for row in client.tables["schools_register"]]
    assert "St John’s CE Primary School" in names
    written = (tmp_path / "schools_register.csv").read_bytes()
    assert "St John’s".encode("utf-8") in written


def test_file_url_carries_the_date():
    assert gias.file_url(TODAY) == "https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata20261128.csv"


def test_register_steps_back_a_day_on_404_and_raises_on_500(monkeypatch):
    asked = []
    statuses = {"20261128": 404, "20261127": 404, "20261126": 200}

    def status(url):
        asked.append(url[-12:-4])
        return statuses[url[-12:-4]]

    monkeypatch.setattr(gias, "_status", status)
    assert gias.newest_date(TODAY) == date(2026, 11, 26)
    assert asked == ["20261128", "20261127", "20261126"]

    statuses["20261127"] = 500
    with pytest.raises(RuntimeError, match="500"):
        gias.newest_date(TODAY)


def test_register_gives_up_after_seven_days(monkeypatch):
    asked = []

    def status(url):
        asked.append(url[-12:-4])
        return 404

    monkeypatch.setattr(gias, "_status", status)
    with pytest.raises(LookupError, match="seven days"):
        gias.newest_date(TODAY)
    assert asked == ["20261128", "20261127", "20261126", "20261125", "20261124", "20261123", "20261122"]


def test_edition_is_the_file_date(monkeypatch):
    monkeypatch.setattr(gias, "_status", lambda url: 200 if url.endswith("20261127.csv") else 404)
    monkeypatch.setattr(gias, "_today", lambda: TODAY)
    assert gias.edition() == "2026-11-27"


def test_load_downloads_the_newest_file_and_replaces_the_table(monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append(url)
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(gias.http, "download", download)
    monkeypatch.setattr(gias, "_status", lambda url: 200)
    monkeypatch.setattr(gias, "_today", lambda: TODAY)
    client = FakeWarehouse()
    assert gias.load(client, tmp_path) == {"schools_register": 17}
    assert fetched == [gias.file_url(TODAY)]
    assert client.tables["schools_register"] == _rows()
