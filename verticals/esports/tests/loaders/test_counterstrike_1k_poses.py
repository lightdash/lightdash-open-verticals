"""Pose loader tests against a tiny pose file written to a temp folder."""

from pathlib import Path

import duckdb
import pytest

from loaders.sources import counterstrike_1k_poses as poses


def _rows(file) -> list[dict]:
    cursor = duckdb.connect().execute(f"select * from '{file}'")
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


@pytest.fixture
def base(tmp_path: Path) -> Path:
    root = tmp_path / "hf"
    folder = root / "labels/map=de_mirage/match=aaa"
    folder.mkdir(parents=True)
    duckdb.connect().execute(
        "copy (select 'aaa' as match_id, r as round_idx, 0::smallint as pov_idx, t::bigint as tick, "
        "18446744073709551615::ubigint as mesh_group_mask, 7::ubigint as capture_frame_id, "
        "[{'position': [1.0, 2.0, 3.0], 'rotation': [0.0, 0.0, 0.0, 1.0], 'scale': 1.0}] as bones "
        f"from (values (0), (1), (2)) a(r), (values (10), (11)) b(t)) to '{folder / 'poses.parquet'}' (format parquet)")
    (root / "metadata").mkdir()
    duckdb.connect().execute(
        "copy (select 'aaa' as match_id, r as round_id from (values (0), (1), (2)) a(r)) "
        f"to '{root / 'metadata/rounds.parquet'}' (format parquet)")
    return root


class FakeWarehouse:
    def __init__(self):
        self.tables: dict[str, list[dict]] = {}
        self.appends: list[tuple[str, int]] = []
        self.swaps: list[tuple[str, str]] = []

    def load_parquet(self, table, file, *, append, cluster_by=None):
        rows = _rows(file)
        self.tables.setdefault(table, []).extend(rows)
        self.appends.append((table, rows[0]["round_idx"]))

    def distinct(self, table, column):
        return {str(r[column]) for r in self.tables.get(table, [])}

    def row_count(self, table):
        return len(self.tables[table]) if table in self.tables else None

    def tables_starting(self, prefix):
        return [name for name in self.tables if name.startswith(prefix)]

    def drop(self, table):
        self.tables.pop(table, None)

    def replace_with(self, source, target):
        self.tables[target] = self.tables.pop(source)
        self.swaps.append((source, target))


SHOWCASE = {"aaa": "de_mirage"}


def test_round_file_holds_one_round_with_its_map(base, tmp_path):
    out = poses.round_file("aaa", "de_mirage", 1, tmp_path / "out.parquet", base=str(base))
    rows = _rows(out)
    assert {r["round_idx"] for r in rows} == {1}
    assert rows[0]["map"] == "de_mirage"
    assert rows[0]["round_key"] == "aaa/1"
    assert rows[0]["bones"][0]["position"] == [1.0, 2.0, 3.0]


def test_load_carries_on_from_rounds_already_held(base, tmp_path):
    client = FakeWarehouse()
    client.tables["cs_poses__incoming_t"] = [{"round_key": "aaa/0", "round_idx": 0}]
    loaded = poses.load(client, tmp_path / "work", base=str(base), showcase=SHOWCASE, tag="t", workers=1, warehouse=client)
    assert sorted(r for _, r in client.appends) == [1, 2]
    assert loaded == {"cs_poses": 5}
    assert client.swaps == [("cs_poses__incoming_t", "cs_poses")]


def test_load_does_not_swap_when_a_round_is_missing(base, tmp_path):
    client = FakeWarehouse()

    def broken(table, file, *, append, cluster_by=None):
        raise RuntimeError("upload failed")

    client.load_parquet = broken
    with pytest.raises(ValueError, match="aaa/0"):
        poses.load(client, tmp_path / "work", base=str(base), showcase=SHOWCASE, tag="t", workers=1, warehouse=client)
    assert client.swaps == []


def test_round_file_keeps_numbers_too_big_for_bigquery_as_text(base, tmp_path):
    """`mesh_group_mask` is an unsigned 64-bit number and BigQuery's whole numbers stop at half its range."""
    rows = _rows(poses.round_file("aaa", "de_mirage", 1, tmp_path / "out.parquet", base=str(base)))
    assert rows[0]["mesh_group_mask"] == "18446744073709551615"
    assert rows[0]["capture_frame_id"] == 7
