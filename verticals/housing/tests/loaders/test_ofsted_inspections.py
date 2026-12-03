import csv
import io
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from loaders.sources import govuk, ofsted_inspections as ofsted
from tests.loaders.fakes import FakeWarehouse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
# The real header and 20 real rows of the "latest inspections as at 31 October 2026" CSV (BOM, CRLF, as published):
# the first 16 rows, then the first with each of SM, RSI and SWK in a category of concern, and the first with a
# non-ASCII character.
SAMPLE = FIXTURES / "ofsted" / "latest_inspections_sample.csv"
ATTACHMENTS = FIXTURES / "govuk" / "ofsted_attachments.json"
NEWEST = "https://assets.publishing.service.gov.uk/media/6af2dfeb8b63641b15a5c8ba/Management_information_-_state-funded_schools_-_latest_inspections_as_at_31_October_2026.csv"


def _text() -> str:
    return SAMPLE.read_bytes().decode("utf-8-sig")


def _rows(text: str | None = None) -> list[list[str]]:
    return list(ofsted.rows(io.StringIO(text if text is not None else _text(), newline="")))


def _published() -> list[list[str]]:
    return list(csv.reader(io.StringIO(_text(), newline="")))


@pytest.fixture
def api(monkeypatch):
    served = json.loads(ATTACHMENTS.read_text())
    seen = []

    def fake(url, **kwargs):
        seen.append(url)
        return served

    monkeypatch.setattr(govuk.http, "get_json", fake)
    return seen


def test_newest_ofsted_file_is_found_by_title_date(api):
    found, day = ofsted.newest_file()
    assert found.url == NEWEST
    assert day == date(2026, 10, 31)
    assert api == [govuk.API + ofsted.PAGE]


def test_edition_is_the_as_at_date(api):
    assert ofsted.edition() == "2026-10-31"


def test_header_is_the_published_one():
    assert ofsted.HEADER == _published()[0]
    assert len(ofsted.HEADER) == 76
    assert len(set(ofsted.COLUMNS)) == 76
    assert ofsted.COLUMNS[:3] == ["web_link", "urn", "laestab"]


def test_null_text_becomes_empty():
    published = _published()[1:]
    rows = _rows()
    assert len(rows) == 20
    assert not any(cell == "NULL" for row in rows for cell in row)
    nulls = [(r, c) for r, row in enumerate(published) for c, cell in enumerate(row) if cell == "NULL"]
    assert nulls
    assert all(rows[r][c] == "" for r, c in nulls)
    # everything else is unchanged, apart from blank categories of concern
    concern = {ofsted.HEADER.index(h) for h in ofsted.CONCERN}
    for got, want in zip(rows, published):
        assert [g for i, g in enumerate(got) if i not in concern and want[i] != "NULL"] == [
            w for i, w in enumerate(want) if i not in concern and w != "NULL"]


def test_a_blank_category_of_concern_is_kept_apart_from_null():
    published = _published()[1:]
    rows = _rows()
    for header in ofsted.CONCERN:
        i = ofsted.HEADER.index(header)
        assert {row[i] for row in published} >= {"", "NULL"}, header
        for got, want in zip(rows, published):
            expected = {"": "none recorded", "NULL": ""}.get(want[i], want[i])
            assert got[i] == expected, (header, want[i])
    assert ofsted.CONCERN == ("Category of concern", "Latest OEIF category of concern", "Most recent category of concern")


def test_codes_in_a_category_of_concern_load_unchanged():
    i = ofsted.HEADER.index("Category of concern")
    assert {"SM", "RSI"} <= {row[i] for row in _rows()}


def test_non_ascii_text_survives():
    assert any(ord(ch) > 127 for row in _rows() for cell in row for ch in cell)


def test_ofsted_header_change_raises():
    text = _text().replace("School name,", "Name of school,", 1)
    assert text != _text()
    with pytest.raises(ValueError, match=r"Ofsted.*position 4.*Name of school"):
        _rows(text)


def test_an_added_column_raises():
    lines = _text().splitlines(keepends=True)
    lines[0] = lines[0].rstrip("\r\n") + ",Extra\r\n"
    with pytest.raises(ValueError, match="position 77"):
        _rows("".join(lines))


def test_a_short_row_raises():
    lines = _text().splitlines(keepends=True)
    lines[2] = lines[2].rstrip("\r\n").rsplit(",", 1)[0] + "\r\n"
    with pytest.raises(ValueError, match="75 cells"):
        _rows("".join(lines))


def test_urn_is_unique():
    lines = _text().splitlines(keepends=True)
    with pytest.raises(ValueError, match="URN"):
        _rows("".join(lines + [lines[1]]))


def test_a_blank_urn_raises():
    published = _published()
    published[1][1] = ""
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(published)
    with pytest.raises(ValueError, match="URN"):
        _rows(buf.getvalue())


def test_load_downloads_the_newest_file_and_replaces_the_table(api, monkeypatch, tmp_path):
    fetched = []

    def download(url, target, **kwargs):
        fetched.append(url)
        shutil.copy(SAMPLE, target)
        return target

    monkeypatch.setattr(ofsted.http, "download", download)
    client = FakeWarehouse()
    assert ofsted.load(client, tmp_path) == {"ofsted_inspections": 20}
    assert fetched == [NEWEST]
    assert client.tables["ofsted_inspections"] == _rows()
    assert [c for c, _ in ofsted.SCHEMA] == ofsted.COLUMNS
