import pytest

from loaders import bq
from loaders.bq import RowCountDropError, last_good_edition, record_load, replace_table
from tests.loaders.fakes import FakeWarehouse

SCHEMA = [("id", "STRING")]


def _csv(tmp_path, n, name="data.csv"):
    path = tmp_path / name
    path.write_text("".join(f"row{i}\n" for i in range(n)))
    return path


def test_first_load_creates_table(tmp_path):
    wh = FakeWarehouse()
    assert replace_table(wh, "sales", _csv(tmp_path, 3), SCHEMA) == 3
    assert wh.row_count("sales") == 3
    assert wh.row_count("sales__incoming") is None


def test_replace_swaps_when_row_count_holds(tmp_path):
    wh = FakeWarehouse()
    replace_table(wh, "sales", _csv(tmp_path, 1000), SCHEMA)
    assert replace_table(wh, "sales", _csv(tmp_path, 950, "new.csv"), SCHEMA) == 950
    assert wh.row_count("sales") == 950


def test_replace_refuses_when_rows_drop_below_ratio(tmp_path):
    wh = FakeWarehouse()
    replace_table(wh, "sales", _csv(tmp_path, 1000), SCHEMA)
    with pytest.raises(RowCountDropError, match="800 rows against 1000"):
        replace_table(wh, "sales", _csv(tmp_path, 800, "short.csv"), SCHEMA)
    assert wh.row_count("sales") == 1000
    assert wh.row_count("sales__incoming") is None


def test_empty_first_load_is_refused(tmp_path):
    wh = FakeWarehouse()
    with pytest.raises(RowCountDropError, match="0 rows"):
        replace_table(wh, "sales", _csv(tmp_path, 0), SCHEMA)
    assert wh.row_count("sales") is None


def test_record_load_appends_a_log_row():
    wh = FakeWarehouse()
    record_load(wh, "price_paid", "price_paid", "2026-10", "success", 42)
    (row,) = wh.read_log()
    assert {k: row[k] for k in ("source_id", "table_name", "edition", "status", "row_count", "message")} == {
        "source_id": "price_paid", "table_name": "price_paid", "edition": "2026-10",
        "status": "success", "row_count": 42, "message": "",
    }
    assert row["loaded_at"]


def test_last_good_edition_ignores_failed_and_skipped():
    wh = FakeWarehouse()
    record_load(wh, "s", "t", "2026-08", "success", 10)
    record_load(wh, "s", "t", "2026-09", "failed", None, "boom")
    record_load(wh, "s", "t", "2026-08", "skipped", None)
    record_load(wh, "other", "t2", "2026-10", "success", 5)
    assert last_good_edition(wh, "s") == "2026-08"


def test_last_good_edition_is_none_before_any_success():
    assert last_good_edition(FakeWarehouse(), "s") is None


@pytest.mark.parametrize("target, expected", [
    (None, bq.DEV_RAW_DATASET),
    ("dev", bq.DEV_RAW_DATASET),
    ("ci", bq.LIVE_RAW_DATASET),
])
def test_raw_dataset_is_dev_unless_target_is_ci(monkeypatch, target, expected):
    if target is None:
        monkeypatch.delenv("DBT_TARGET", raising=False)
    else:
        monkeypatch.setenv("DBT_TARGET", target)
    assert bq.raw_dataset() == expected


def test_warehouse_defaults_to_raw_dataset(monkeypatch):
    import sys
    import types

    seen = {}

    class FakeClient:
        def __init__(self, project=None, location=None):
            seen["project"] = project

    fake_bigquery = types.SimpleNamespace(Client=FakeClient)
    google_cloud = types.ModuleType("google.cloud")
    google_cloud.bigquery = fake_bigquery
    monkeypatch.setitem(sys.modules, "google.cloud", google_cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", fake_bigquery)

    monkeypatch.delenv("DBT_TARGET", raising=False)
    assert bq.Warehouse()._dataset == "lightdash-analytics.lightdash_demo_housing_dev_raw"
    monkeypatch.setenv("DBT_TARGET", "ci")
    assert bq.Warehouse()._dataset == "lightdash-analytics.lightdash_demo_housing_raw"
    assert bq.Warehouse(dataset="other")._dataset == "lightdash-analytics.other"
