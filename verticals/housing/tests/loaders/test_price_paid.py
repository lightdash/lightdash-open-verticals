from types import SimpleNamespace
import csv
from pathlib import Path

from loaders.sources import price_paid
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "pp_sample.csv"


class _Response:
    def __init__(self, headers=None, body=b""):
        self.headers = headers or {}
        self._body = body
        self.raw = SimpleNamespace(tell=lambda: len(body))  # bytes received over the wire

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_schema_has_sixteen_columns_in_file_order():
    assert [name for name, _ in price_paid.SCHEMA] == [
        "transaction_id", "price", "date_of_transfer", "postcode", "property_type", "old_new",
        "duration", "paon", "saon", "street", "locality", "town_city", "district", "county",
        "ppd_category_type", "record_status",
    ]
    assert dict(price_paid.SCHEMA)["price"] == "INT64"


def test_sample_parses_to_sixteen_fields_per_row():
    rows = list(csv.reader(FIXTURE.open(newline="")))
    assert len(rows) == 20
    assert {len(row) for row in rows} == {16}
    assert any("," in row[7] for row in rows), "fixture should include a comma inside an address"
    assert any(row[3] == "" for row in rows), "fixture should include a sale with no postcode"


def test_edition_is_the_date_the_file_was_last_modified(monkeypatch):
    seen = {}

    def head(url, **kwargs):
        seen["url"] = url
        return _Response(headers={"Last-Modified": "Wed, 28 Oct 2026 10:12:01 GMT"})

    monkeypatch.setattr(price_paid.requests, "head", head)
    assert price_paid.edition() == "2026-10-28"
    assert seen["url"] == price_paid.URL


def test_edition_follows_the_publishers_redirects(monkeypatch):
    """The publisher moves the file between hosts and redirects; a redirect has no file date."""
    seen = {}

    def head(url, **kwargs):
        seen.update(kwargs)
        return _Response(headers={"Last-Modified": "Fri, 27 Nov 2026 06:26:56 GMT"})

    monkeypatch.setattr(price_paid.requests, "head", head)
    assert price_paid.edition() == "2026-11-27"
    assert seen.get("allow_redirects") is True


def test_load_downloads_the_file_and_replaces_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(price_paid.requests, "get",
                        lambda url, **kwargs: _Response(body=FIXTURE.read_bytes()))
    wh = FakeWarehouse()
    assert price_paid.load(wh, tmp_path) == {"price_paid": 20}
    assert wh.row_count("price_paid") == 20
    assert {len(row) for row in wh.tables["price_paid"]} == {16}
