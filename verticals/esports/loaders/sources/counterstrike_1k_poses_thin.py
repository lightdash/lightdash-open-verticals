"""CounterStrike-1K body poses, thinned as they load: enough to animate a figure, at a fraction of the size.

The full pose data is 8 to 20 GB a match (see `counterstrike_1k_poses`). This keeps, for the matches in `MATCHES`:

- players' bodies only (not weapons, gloves or the first-person copies),
- as seen from one of the ten views (the bodies are in world coordinates, so one view has all ten players),
- PER_SECOND times a second, out of the 32 recorded,
- each joint's position rounded to a whole game unit (about 2 cm), without rotations.

Each match's file is downloaded whole (8 to 20 GB, deleted afterwards) and about 60,000 rows are kept.

Raw table: `cs_poses_thin`: `map, match_id, round_idx, tick, frame_idx, player_slot, model, joints`. `joints` is a
list of whole numbers, x, y, z for each joint in the model's own joint order. The dataset does not name the joints.
`player_slot` is the game's seat number, not this project's player number; dbt matches the two by position.

Edition: a hash of the chosen matches' pose file ids and of the thinning settings.

Licence: CC BY-NC 4.0, to the extent of the authors' rights. Counter-Strike 2 and its assets remain Valve's property.
"""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from loaders.sources.counterstrike_1k import BASE, TREE, _copy, fetch

TABLE = "cs_poses_thin"
CLUSTER = ["map", "match_id", "round_idx"]
FRAMES_PER_SECOND = 32
PER_SECOND = 2
VIEW = 0
# Match id -> map. The first is also loaded in full, so the two can be compared in the replay.
MATCHES = {
    "450ff03109": "de_mirage",
    "8a22b64006": "de_overpass",
    "60eb9fd58b": "de_cache",
}


def edition(session=None) -> str:
    session = session or requests.Session()
    lines = [f"view={VIEW};per_second={PER_SECOND}"]
    for match_id, map_name in sorted(MATCHES.items()):
        response = session.get(f"{TREE}/labels/map={map_name}/match={match_id}", timeout=60)
        response.raise_for_status()
        lines += [f"{f['path']}:{f['oid']}" for f in response.json() if f["path"].endswith("/poses.parquet")]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


def thin_file(match_id: str, map_name: str, out: Path, *, base: str = BASE) -> Path:
    """One match's poses, thinned."""
    remote = f"{base}/labels/map={map_name}/match={match_id}/poses.parquet"
    source = fetch(remote, out.with_suffix(".download"))
    try:
        return _thin(source, map_name, out)
    finally:
        if str(source) != remote:
            source.unlink(missing_ok=True)


def _thin(source: Path, map_name: str, out: Path) -> Path:
    every = FRAMES_PER_SECOND // PER_SECOND
    return _copy(
        f"select '{map_name}' as map, match_id, round_idx, tick, frame_idx, player_slot, model, "
        "flatten([[round(b.position[1]), round(b.position[2]), round(b.position[3])] for b in bones])::integer[] as joints "
        f"from read_parquet('{source}', hive_partitioning=false) "
        f"where pov_idx = {VIEW} and not viewmodel and frame_idx % {every} = 0 "
        "and model like 'agents/models/%' and model not like '%/arms/%'", out)


def load(client, workdir: Path, *, base: str = BASE, matches: dict[str, str] | None = None, workers: int = 1) -> dict[str, int]:
    matches = MATCHES if matches is None else matches
    workdir = Path(workdir)
    incoming = f"{TABLE}__incoming"
    client.drop(incoming)  # small enough to start again each time

    def one(item: tuple[str, str]) -> Path:
        match_id, map_name = item
        return thin_file(match_id, map_name, workdir / f"poses-thin-{match_id}.parquet", base=base)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        files = list(pool.map(one, matches.items()))
    for file in files:
        client.load_parquet(incoming, file, append=True, cluster_by=CLUSTER)
        file.unlink(missing_ok=True)
    loaded = client.distinct(incoming, "match_id")
    if loaded != set(matches):
        raise ValueError(f"{TABLE}: expected poses for {sorted(matches)}, loaded {sorted(loaded)}. Nothing was replaced.")
    client.replace_with(incoming, TABLE)
    return {TABLE: client.row_count(TABLE)}
