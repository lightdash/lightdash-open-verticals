"""Loader tests against a tiny copy of the dataset's layout written to a temp folder."""

from pathlib import Path

import duckdb
import pytest

from loaders.sources import counterstrike_1k as cs

MATCHES = {"aaa": "de_mirage", "bbb": "de_nuke"}


def _write(sql: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    duckdb.connect().execute(f"copy ({sql}) to '{out}' (format parquet)")


def _rows(file) -> list[dict]:
    cursor = duckdb.connect().execute(f"select * from '{file}'")
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


@pytest.fixture
def base(tmp_path: Path) -> Path:
    root = tmp_path / "hf"
    values = ", ".join(f"('{m}', '{name}', 20, 100, 2, 60.0, '{m}sha', null)" for m, name in MATCHES.items())
    _write(f"select * from (values {values}) t(match_id, map, num_clips, num_frames, num_rounds, duration_seconds, demo_sha256, hltv_url)",
           root / "metadata/matches.parquet")
    _write("select m as match_id, r as round_id, 10 as num_clips, 50 as num_frames, 30.0 as duration_seconds "
           "from (values ('aaa'), ('bbb'), ('zzz')) a(m), (values (0), (1)) b(r)", root / "metadata/rounds.parquet")
    _write("select * from (values ('aaa', 'aaasha', 'train'), ('bbb', 'bbbsha', 'test')) t(match_id, demo_sha256, split)",
           root / "releases/1k/matches.parquet")
    for match, name in MATCHES.items():
        folder = root / f"labels/map={name}/match={match}"
        _write("select 1::bigint as tick, 0 as round_idx, 'round_start' as event", folder / "events.parquet")
        _write("select 1::bigint as tick, 3::usmallint as player_id, 0 as round_idx, [4, 45]::usmallint[] as inventory_ids",
               folder / "states.parquet")
        _write("select 1::bigint as tick, 3::usmallint as player_id, 0 as round_idx, true as fire", folder / "actions.parquet")
    return root


class FakeWarehouse:
    """Keeps what was loaded as lists of rows, so tests can look at the result."""

    def __init__(self):
        self.tables: dict[str, list[dict]] = {}
        self.appends: list[tuple[str, str]] = []
        self.swaps: list[tuple[str, str]] = []

    def load_parquet(self, table, file, *, append, cluster_by=None):
        rows = _rows(file)
        if append:
            self.tables.setdefault(table, []).extend(rows)
            self.appends.append((table, rows[0]["match_id"]))
        else:
            self.tables[table] = rows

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


FILES = [
    {"path": "metadata/matches.parquet", "oid": "1"},
    {"path": "releases/1k/matches.parquet", "oid": "2"},
    {"path": "labels/map=de_mirage/match=aaa/states.parquet", "oid": "3"},
    {"path": "labels/map=de_mirage/match=aaa/events.parquet", "oid": "4"},
]


def test_edition_ignores_video_and_pose_files():
    extra = FILES + [{"path": "shards/x.tar", "oid": "9"}, {"path": "labels/map=de_mirage/match=aaa/poses.parquet", "oid": "8"}]
    assert cs.edition(extra) == cs.edition(FILES)
    changed = [dict(f, oid="changed") if f["path"].endswith("states.parquet") else f for f in FILES]
    assert cs.edition(changed) != cs.edition(FILES)


def test_match_file_adds_match_and_map(base, tmp_path):
    out = cs.match_file("aaa", "de_mirage", "states.parquet", tmp_path / "out.parquet", base=str(base))
    rows = _rows(out)
    assert rows[0]["match_id"] == "aaa"
    assert rows[0]["map"] == "de_mirage"
    assert "match" not in rows[0]
    assert rows[0]["inventory_ids"] == [4, 45]


def test_pending_skips_loaded_matches():
    assert cs.pending({"a", "b", "c"}, {"b"}) == ["a", "c"]


def test_load_resumes_without_duplicates(base, tmp_path):
    client = FakeWarehouse()
    client.tables["cs_states__incoming_new"] = [{"match_id": "aaa", "tick": 1}]
    loaded = cs.load(client, tmp_path / "work", base=str(base), expected=None, workers=1, tag="new")
    assert [m for table, m in client.appends if table == "cs_states__incoming_new"] == ["bbb"]
    assert sorted(r["match_id"] for r in client.tables["cs_states"]) == ["aaa", "bbb"]
    assert loaded == {"cs_matches": 2, "cs_rounds": 4, "cs_events": 2, "cs_states": 2, "cs_actions": 2}
    assert client.tables["cs_matches"][0]["split"] in {"train", "test"}


def test_load_refuses_wrong_totals(base, tmp_path):
    (base / "labels/map=de_nuke/match=bbb/states.parquet").unlink()
    client = FakeWarehouse()
    with pytest.raises(ValueError, match="bbb"):
        cs.load(client, tmp_path / "work", base=str(base), expected=None, workers=1)
    assert client.swaps == []


def test_edition_ignores_matches_outside_the_release():
    other = FILES + [{"path": "labels/map=de_nuke/match=zzz/states.parquet", "oid": "7"}]
    assert cs.edition(other, match_ids={"aaa"}) == cs.edition(FILES, match_ids={"aaa"})


def test_load_puts_several_matches_in_one_job(base, tmp_path):
    """BigQuery limits how often one table can be changed, so matches are loaded in batches, not one job each."""
    client = FakeWarehouse()
    cs.load(client, tmp_path / "work", base=str(base), expected=None, workers=1)
    assert len([t for t, _ in client.appends if t.startswith("cs_events__incoming")]) == 1
    assert sorted(r["match_id"] for r in client.tables["cs_events"]) == ["aaa", "bbb"]


def test_load_does_not_reuse_a_holding_table_from_another_edition(base, tmp_path):
    """A load that died under an older edition must not have its matches mixed into a newer one."""
    client = FakeWarehouse()
    client.tables["cs_states__incoming_old"] = [{"match_id": "aaa", "tick": 1}]
    cs.load(client, tmp_path / "work", base=str(base), expected=None, workers=1, tag="new")
    assert sorted(m for t, m in client.appends if t == "cs_states__incoming_new") == ["aaa"]
    assert len(client.tables["cs_states"]) == 2
    assert "cs_states__incoming_old" not in client.tables  # left-over holding tables are cleared once the load succeeds


def test_load_refuses_matches_that_left_the_release(base, tmp_path):
    client = FakeWarehouse()
    client.tables["cs_states__incoming_new"] = [{"match_id": "gone", "tick": 1}]
    with pytest.raises(ValueError, match="gone"):
        cs.load(client, tmp_path / "work", base=str(base), expected=None, workers=1, tag="new")
    assert client.swaps == []
