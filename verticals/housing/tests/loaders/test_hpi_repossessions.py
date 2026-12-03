from types import SimpleNamespace
from datetime import date
from pathlib import Path

import pytest
import requests

from loaders.sources import hpi_repossessions as rep
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "hpi_repossessions_sample.csv"


class _Response:
    def __init__(self, status=200, body=b""):
        self.status_code = status
        self._body = body
        self.raw = SimpleNamespace(tell=lambda: len(body))  # bytes received over the wire
        self.headers = {}

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _published(*months):
    def head(url, **kwargs):
        return _Response(200 if any(url.endswith(f"-{m}.csv") for m in months) else 404)
    return head


def _text(replace=None, drop=None):
    text = FIXTURE.read_text()
    if replace:
        text = text.replace(*replace)
    if drop:
        text = "".join(line for line in text.splitlines(keepends=True) if drop not in line)
    return text


def _read(text=None, edition="2026-09"):
    return rep.read_repossessions((text or FIXTURE.read_text()).splitlines(keepends=True), edition=edition)


# --- finding the edition -------------------------------------------------------------------

def test_edition_falls_back_on_404_to_the_newest_published_month(monkeypatch):
    monkeypatch.setattr(requests, "head", _published("2026-09", "2026-08"))
    monkeypatch.setattr(rep, "_today", lambda: date(2026, 11, 26))
    assert rep.edition() == "2026-09"


def test_the_repossession_file_name_is_probed():
    assert rep.URL.endswith("/Repossession-{month}.csv")


def test_a_server_error_raises_instead_of_falling_back(monkeypatch):
    def head(url, **kwargs):
        return _Response(503 if url.endswith("-2026-11.csv") else 200)
    monkeypatch.setattr(requests, "head", head)
    monkeypatch.setattr(rep, "_today", lambda: date(2026, 11, 26))
    with pytest.raises(IOError, match="repossession file for 2026-11 returned HTTP 503"):
        rep.edition()


# --- reading the file ----------------------------------------------------------------------

def test_rows_are_returned_as_published_with_11_areas_a_month():
    rows = _read()
    assert len(rows) == 55
    assert rows[0] == ["01/03/2026", "East Midlands", "E12000004", "14"]


def test_the_file_two_months_behind_its_name_is_accepted():
    # the file named 2026-09 ends at July 2026
    assert len(_read(edition="2026-09")) == 55


def test_a_file_more_than_four_months_behind_the_edition_raises():
    with pytest.raises(ValueError, match=r"newest month 2026-07 is more than four months before the edition month 2026-12"):
        _read(edition="2026-12")


def test_exactly_four_months_behind_is_accepted():
    assert len(_read(edition="2026-11")) == 55


def test_header_is_checked():
    with pytest.raises(ValueError, match=r"column 4.*SalesVolume.*Sales"):
        _read(_text(replace=("SalesVolume", "Sales")))


def test_a_wide_row_raises_naming_the_line():
    lines = FIXTURE.read_text().splitlines(keepends=True)
    lines[2] = lines[2].rstrip("\r\n") + ",9\r\n"
    with pytest.raises(ValueError, match="line 3 has 5 cells"):
        _read("".join(lines))


def test_a_date_not_on_the_first_of_the_month_raises():
    with pytest.raises(ValueError, match=r"line 2.*date.*02/03/2026"):
        _read(_text(replace=("01/03/2026", "02/03/2026")))


def test_a_non_integer_volume_raises():
    with pytest.raises(ValueError, match=r"line 2.*SalesVolume.*1e3"):
        _read(_text(replace=("E12000004,14", "E12000004,1e3")))


def test_a_blank_volume_is_kept_empty_not_zero():
    rows = _read(_text(replace=("E12000004,14", "E12000004,")))
    assert rows[0][3] == ""


def test_a_missing_month_raises():
    with pytest.raises(ValueError, match=r"gap in the months between 2026-03 and 2026-05"):
        _read(_text(drop="/04/2026"))


def test_a_repeated_month_and_area_raises_naming_it():
    lines = FIXTURE.read_text().splitlines(keepends=True)
    lines.append(lines[1])
    with pytest.raises(ValueError, match=r"repeated key \(date, area code\).*01/03/2026.*E12000004"):
        _read("".join(lines))


def test_a_month_with_a_different_set_of_areas_raises():
    with pytest.raises(ValueError, match=r"2026-05 has 10 areas, expected 11"):
        _read(_text(drop="01/05/2026,London"))


def test_a_file_without_the_nine_english_regions_raises():
    text = _text().replace("E12", "E99")
    with pytest.raises(ValueError, match="only 0 region rows, expected at least 9"):
        _read(text)


# --- loading -------------------------------------------------------------------------------

def test_load_replaces_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "head", _published("2026-09"))
    monkeypatch.setattr(requests, "get", lambda url, **kw: _Response(body=FIXTURE.read_bytes()))
    monkeypatch.setattr(rep, "_today", lambda: date(2026, 11, 26))
    wh = FakeWarehouse()
    assert rep.load(wh, tmp_path) == {"hpi_repossessions": 55}
    assert wh.tables["hpi_repossessions"][0] == ["01/03/2026", "East Midlands", "E12000004", "14"]


def test_a_stale_file_leaves_the_table_alone(monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "head", _published("2026-12"))
    monkeypatch.setattr(requests, "get", lambda url, **kw: _Response(body=FIXTURE.read_bytes()))
    monkeypatch.setattr(rep, "_today", lambda: date(2026, 12, 20))
    wh = FakeWarehouse()
    wh.tables["hpi_repossessions"] = [["old"]]
    with pytest.raises(ValueError, match="more than four months"):
        rep.load(wh, tmp_path)
    assert wh.tables["hpi_repossessions"] == [["old"]]


def test_a_non_ascii_digit_in_volume_raises():
    with pytest.raises(ValueError, match=r"line 2.*SalesVolume"):
        _read(_text(replace=("E12000004,14", "E12000004,١٤")))
