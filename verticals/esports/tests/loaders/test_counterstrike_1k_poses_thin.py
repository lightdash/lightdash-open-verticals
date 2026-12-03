"""Thinned pose loader: keeps players' bodies from one view, a few times a second, as whole-number joint positions."""

from pathlib import Path

import duckdb
import pytest

from loaders.sources import counterstrike_1k_poses_thin as thin


def _rows(file) -> list[dict]:
    cursor = duckdb.connect().execute(f"select * from '{file}' order by frame_idx, player_slot")
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


@pytest.fixture
def base(tmp_path: Path) -> Path:
    folder = tmp_path / "hf/labels/map=de_mirage/match=aaa"
    folder.mkdir(parents=True)
    bones = "[{'position': [1.4, 2.6, 3.0], 'rotation': [0.0, 0.0, 0.0, 1.0], 'scale': 1.0}, {'position': [4.0, 5.0, 6.0], 'rotation': [0.0, 0.0, 0.0, 1.0], 'scale': 1.0}]"
    rows = [
        # pov, frame, slot, model, viewmodel
        (0, 0, 1, "agents/models/ctm_sas/ctm_sas.vmdl", "false"),        # kept
        (0, 0, 1, "agents/models/ctm_sas/ctm_sas.vmdl", "true"),         # first-person copy: dropped
        (0, 0, 1, "agents/models/shared/arms/glove.vmdl", "false"),      # gloves: dropped
        (0, 0, 1, "weapons/models/ak47/weapon_rif_ak47.vmdl", "false"),  # weapon: dropped
        (1, 0, 1, "agents/models/ctm_sas/ctm_sas.vmdl", "false"),        # another view: dropped
        (0, 5, 1, "agents/models/ctm_sas/ctm_sas.vmdl", "false"),        # between kept frames: dropped
        (0, 16, 2, "agents/models/tm_phoenix/tm_phoenix.vmdl", "false"),  # kept
    ]
    values = ", ".join(f"('aaa', 0, {pov}::smallint, {1000 + frame * 2}::bigint, {frame}::uinteger, {slot}::usmallint, '{model}', {vm}, {bones})"
                       for pov, frame, slot, model, vm in rows)
    duckdb.connect().execute(
        f"copy (select * from (values {values}) t(match_id, round_idx, pov_idx, tick, frame_idx, player_slot, model, viewmodel, bones)) "
        f"to '{folder / 'poses.parquet'}' (format parquet)")
    return tmp_path / "hf"


def test_thin_file_keeps_only_players_bodies_from_one_view_twice_a_second(base, tmp_path):
    out = thin.thin_file("aaa", "de_mirage", tmp_path / "out.parquet", base=str(base))
    rows = _rows(out)
    assert [(r["frame_idx"], r["player_slot"]) for r in rows] == [(0, 1), (16, 2)]
    assert rows[0]["map"] == "de_mirage" and rows[0]["match_id"] == "aaa"
    assert rows[0]["joints"] == [1, 3, 3, 4, 5, 6]  # x, y, z of each joint, rounded
