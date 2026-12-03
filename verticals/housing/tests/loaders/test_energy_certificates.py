from types import SimpleNamespace
import csv
import io
import zipfile
from pathlib import Path

import pytest

from loaders.sources import energy_certificates as epc
from tests.loaders.fakes import FakeWarehouse

# The published header of every certificates-<year>.csv in the November 2026 zip (93 lowercase columns, UTF-8,
# no byte order mark, LF) and three hand-made rows: every address field blank, made-up certificate numbers and
# UPRNs, and the register's missing-value markers in kept columns.
SAMPLE = Path(__file__).resolve().parents[1] / "fixtures" / "energy_certificates" / "certificates_sample.csv"
TOKEN = "test-token-must-never-appear"
SIGNED = "https://example-bucket.s3.eu-west-2.amazonaws.com/full-load/domestic-csv.zip?X-Amz-Signature=secret"


def _sample_text() -> str:
    return SAMPLE.read_text(encoding="utf-8")


def _header() -> list[str]:
    return _sample_text().splitlines()[0].split(",")


def _with_addresses() -> str:
    """The sample with something in every address field, to prove none of it is written."""
    rows = list(csv.reader(io.StringIO(_sample_text())))
    header = [h.upper() for h in rows[0]]
    for row in rows[1:]:
        for column in epc.NEVER:
            row[header.index(column)] = f"SECRET {column}"
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def _write(text: str, where: str = "certificates-2026.csv") -> list[list[str]]:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(epc.KEEP)
    epc.write_rows(io.StringIO(text), writer, where=where)
    return list(csv.reader(io.StringIO(out.getvalue())))


def _zip(path: Path, members: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in members.items():
            archive.writestr(name, text)
    return path


class _Response:
    def __init__(self, status, *, headers=None, body=b"", payload=None):
        self.status_code = status
        self.headers = headers or {}
        self._body = body
        self.raw = SimpleNamespace(tell=lambda: len(body))  # bytes received over the wire
        self._payload = payload

    def json(self):
        return self._payload

    def iter_content(self, chunk_size):
        yield self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv(epc.TOKEN_VARIABLE, TOKEN)


def test_no_address_field_is_written():
    assert not epc.NEVER & set(epc.KEEP)
    assert epc.NEVER <= {h.upper() for h in _header()}, "the sample must carry every address column"
    written = _write(_with_addresses())
    assert written[0] == epc.KEEP
    assert len(written) == 4
    assert not [cell for row in written for cell in row if "SECRET" in cell]
    assert [c for c, _ in epc.SCHEMA] == epc.KEEP


def test_kept_values_are_read_by_name_not_position():
    written = _write(_sample_text())
    first = dict(zip(written[0], written[1]))
    assert first["UPRN"] == "100000000001"
    assert first["CURRENT_ENERGY_EFFICIENCY"] == "59"
    assert first["CONSTRUCTION_AGE_BAND"] == "England and Wales: 1900-1929"
    assert first["LOCAL_AUTHORITY"] == "E08000025"


def test_a_header_without_a_kept_column_raises_naming_the_file():
    text = _sample_text().replace("total_floor_area,", "floor_area_total,", 1)
    with pytest.raises(ValueError, match=r"certificates-2019\.csv: header has no column \['TOTAL_FLOOR_AREA'\]"):
        _write(text, where="certificates-2019.csv")


def test_a_new_unknown_column_is_ignored_not_loaded():
    rows = list(csv.reader(io.StringIO(_sample_text())))
    rows = [["brand_new_column", *row] for row in rows]
    rows[1][0], rows[2][0], rows[3][0] = "x1", "x2", "x3"
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    written = _write(out.getvalue())
    assert written[0] == epc.KEEP
    assert written == _write(_sample_text())


@pytest.mark.parametrize("marker", [
    "INVALID!", "NO DATA!", "N/A", "Not recorded", "Not Recorded", "null", "NULL", "",
    "To be used only when there is no heating/hot-water system (for backward compatibility only)",
])
def test_missing_markers_become_empty(marker):
    assert epc.clean(marker) == ""
    assert epc.clean(f" {marker} ") == ""


def test_missing_markers_in_the_sample_become_empty():
    written = [dict(zip(_write(_sample_text())[0], row)) for row in _write(_sample_text())[1:]]
    assert written[1]["CONSTRUCTION_AGE_BAND"] == ""  # NO DATA!
    assert written[1]["MAIN_FUEL"] == ""  # INVALID!
    assert written[1]["NUMBER_HABITABLE_ROOMS"] == ""  # N/A
    assert written[2]["MAIN_FUEL"] == ""  # for backward compatibility only
    assert written[2]["LOCAL_AUTHORITY"] == ""  # null
    assert written[0]["BUILT_FORM"] == ""  # Not Recorded
    assert written[0]["CURRENT_ENERGY_RATING"] == "D"


def test_real_values_are_kept():
    for value in ["D", "59", "England and Wales: before 1900", "0", "Not defined - use in the case of a new dwelling"]:
        assert epc.clean(value) == value


def test_a_missing_token_raises_naming_the_variable(monkeypatch, tmp_path):
    monkeypatch.delenv(epc.TOKEN_VARIABLE, raising=False)
    calls = []
    monkeypatch.setattr(epc.requests, "get", lambda *a, **k: calls.append(a))
    with pytest.raises(RuntimeError, match="EPC_API_TOKEN is not set"):
        epc.edition()
    with pytest.raises(RuntimeError, match="EPC_API_TOKEN is not set"):
        epc.load(FakeWarehouse(), tmp_path)
    assert not calls, "nothing is requested without a token"


def test_a_403_raises_without_printing_the_token(token, monkeypatch, capsys):
    monkeypatch.setattr(epc.requests, "get", lambda url, **kwargs: _Response(403, body=b"Access denied"))
    with pytest.raises(epc.TokenRefused) as error:
        epc.edition()
    message = str(error.value)
    assert "403" in message and "EPC_API_TOKEN" in message
    assert TOKEN not in message and TOKEN not in repr(error.value)
    out = capsys.readouterr()
    assert TOKEN not in out.out + out.err


def test_edition_is_the_snapshot_date(token, monkeypatch):
    sent = []

    def get(url, **kwargs):
        sent.append((url, kwargs["headers"]))
        info = {"fileSize": 8317784039, "lastUpdated": "2026-11-01T02:44:23.000+00:00"}
        return _Response(200, payload={"data": info})

    monkeypatch.setattr(epc.requests, "get", get)
    assert epc.edition() == "snapshot 2026-11-01"
    assert sent == [(epc.INFO_URL, {"Authorization": f"Bearer {TOKEN}"})]


def test_the_token_is_not_sent_to_the_file_store_and_its_address_is_not_shown(token, monkeypatch, tmp_path):
    sent, redirects = [], []

    def get(url, **kwargs):
        sent.append((url, kwargs.get("headers")))
        redirects.append(kwargs.get("allow_redirects", True))
        if url == epc.FILE_URL:
            return _Response(302, headers={"Location": SIGNED})
        return _Response(403)

    monkeypatch.setattr(epc.requests, "get", get)
    with pytest.raises(RuntimeError) as error:
        epc.download(tmp_path / "file.zip")
    assert sent[0] == (epc.FILE_URL, {"Authorization": f"Bearer {TOKEN}"})
    assert redirects[0] is False, "requests must not follow the redirect itself, or it decides what the token goes to"
    assert sent[1] == (SIGNED, None), "the pre-signed address is fetched without the token"
    assert "Signature" not in str(error.value) and "s3" not in str(error.value)


def _serve(monkeypatch, archive: Path):
    def download(target):
        Path(target).write_bytes(archive.read_bytes())
        return Path(target)

    monkeypatch.setattr(epc, "download", download)


def test_every_yearly_member_is_read(token, monkeypatch, tmp_path):
    years = {f"certificates-{year}.csv": _sample_text() for year in range(2008, 2027)}
    recommendations = {
        f"recommendations-{year}.csv": "certificate_number,improvement_item\n0,1\n" for year in range(2008, 2027)
    }
    archive = _zip(tmp_path / "source.zip", {**recommendations, **years})
    _serve(monkeypatch, archive)
    warehouse = FakeWarehouse()
    workdir = tmp_path / "work"
    assert epc.load(warehouse, workdir) == {"energy_certificates": 19 * 3}
    assert len(warehouse.tables["energy_certificates"]) == 19 * 3
    assert not (workdir / "domestic-csv.zip").exists(), "the zip is deleted once read"


def test_a_missing_year_raises():
    names = [f"certificates-{year}.csv" for year in range(2008, 2027) if year != 2015]
    with pytest.raises(LookupError, match=r"missing years \[2015\]"):
        epc.yearly_members(names)
    with pytest.raises(LookupError, match="missing years"):
        epc.yearly_members([f"certificates-{year}.csv" for year in range(2009, 2027)])
    with pytest.raises(LookupError, match="no certificates"):
        epc.yearly_members(["recommendations-2026.csv"])


def test_a_short_row_raises_naming_the_file_and_line():
    text = _sample_text() + "only,three,cells\n"
    with pytest.raises(ValueError, match=r"certificates-2026\.csv line 5: 3 cells, the header has 93"):
        _write(text)


def test_a_kept_column_named_twice_raises_naming_the_file():
    rows = list(csv.reader(io.StringIO(_sample_text())))
    rows = [[*row, row[rows[0].index("uprn")]] for row in rows]
    rows[0][-1] = "UPRN"  # the same column again, in another case
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    with pytest.raises(ValueError, match=r"certificates-2012\.csv: header has column 'UPRN' twice"):
        _write(out.getvalue(), where="certificates-2012.csv")
