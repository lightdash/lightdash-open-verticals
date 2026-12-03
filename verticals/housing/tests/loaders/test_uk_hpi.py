from types import SimpleNamespace
from datetime import date
from pathlib import Path

import pytest
import requests

from loaders.sources import uk_hpi
from tests.loaders.fakes import FakeWarehouse

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "hpi_sample.csv"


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


def test_edition_falls_back_to_latest_published_month(monkeypatch):
    monkeypatch.setattr(requests, "head", _published("2026-09", "2026-08"))
    assert uk_hpi.edition(today=date(2026, 11, 26)) == "2026-09"


def test_edition_crosses_a_year_boundary(monkeypatch):
    monkeypatch.setattr(requests, "head", _published("2025-11"))
    assert uk_hpi.edition(today=date(2026, 1, 15)) == "2025-11"


def test_no_file_in_six_months_raises(monkeypatch):
    monkeypatch.setattr(requests, "head", _published("2026-04"))
    with pytest.raises(LookupError, match="no UK House Price Index file found for the six months to 2026-11"):
        uk_hpi.edition(today=date(2026, 11, 26))


def test_header_names_are_normalised():
    header = ["Date", "RegionName", "AreaCode", "AveragePrice", "IndexSA", "1m%Change", "12m%Change",
              "SemiDetachedPrice", "Detached1m%Change", "FTBPrice", "FOO12m%Change", "NewSalesVolume"]
    assert uk_hpi.normalise_header(header) == [
        "date", "region_name", "area_code", "average_price", "index_sa", "all_1m_pct_change",
        "all_12m_pct_change", "semi_detached_price", "detached_1m_pct_change", "ftb_price",
        "foo_12m_pct_change", "new_sales_volume"]


def test_schema_keeps_text_columns_as_strings():
    schema = dict(uk_hpi.schema_for(["date", "region_name", "area_code", "average_price"]))
    assert schema == {"date": "STRING", "region_name": "STRING", "area_code": "STRING", "average_price": "FLOAT64"}


def test_load_reads_the_header_and_replaces_the_table(monkeypatch, tmp_path):
    monkeypatch.setattr(requests, "head", _published("2026-09"))
    monkeypatch.setattr(requests, "get", lambda url, **kw: _Response(body=FIXTURE.read_bytes()))
    monkeypatch.setattr(uk_hpi, "_today", lambda: date(2026, 11, 26))
    wh = FakeWarehouse()
    assert uk_hpi.load(wh, tmp_path) == {"uk_hpi": 5}
    assert wh.tables["uk_hpi"][0][:3] == ["01/01/2004", "Aberdeenshire", "S12000034"]


def test_server_error_on_the_newest_month_raises_instead_of_falling_back(monkeypatch):
    def head(url, **kwargs):
        return _Response(503 if url.endswith("-2026-11.csv") else 200)
    monkeypatch.setattr(requests, "head", head)
    with pytest.raises(IOError, match="503"):
        uk_hpi.edition(today=date(2026, 11, 26))
