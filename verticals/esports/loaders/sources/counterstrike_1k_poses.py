"""CounterStrike-1K body poses for five showcase matches, loaded in full.

The dataset records every player's skeleton (and the weapons and gloves attached to it) 32 times a second, once for
each of the ten players' views: about 45 million rows and 8 to 20 GB a match. That is far too much to load for all
318 matches, so this loads the five matches in `SHOWCASE`, one on each of five maps, chosen as the longest and
closest games.

Raw table: `cs_poses`, in its own dataset `lightdash_demo_esports_poses_raw`, which is billed on compressed size
(about 70 GB) and not on BigQuery's own count of it (several times more). Columns are the published ones (`mesh_group_mask` as text, because it is too big a number for BigQuery), with `map`
and `round_key` (match and round, used to carry on a stopped load) added. `bones` is a list of joints, each with a
position, a rotation and a scale.

Each match's file is downloaded whole (deleted afterwards), then loaded a round at a time. If
the load stops, running it again carries on from the rounds already held. The live table is replaced only when every
round of every showcase match is in.

Edition: a hash of the five pose files' ids.

Licence: CC BY-NC 4.0, to the extent of the authors' rights. Counter-Strike 2 and its assets remain Valve's property.
"""

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import requests

from loaders.sources.counterstrike_1k import BASE, HF_REPO, TREE, _copy, fetch

DATASET = "lightdash_demo_esports_poses_raw"
TABLE = "cs_poses"
CLUSTER = ["map", "match_id", "round_idx", "pov_idx"]
# Match id -> map. The match with the most rounds kept on each map, closest score first.
SHOWCASE = {
    "450ff03109": "de_mirage",
    "cfaab1d06d": "de_inferno",
    "7def932888": "de_dust2",
    "24fb3a5980": "de_nuke",
    "8a28096ee3": "de_ancient",
}


def _source(match_id: str, map_name: str, base: str) -> str:
    return f"{base}/labels/map={map_name}/match={match_id}/poses.parquet"


def edition(session=None) -> str:
    session = session or requests.Session()
    lines = []
    for match_id, map_name in sorted(SHOWCASE.items()):
        response = session.get(f"{TREE}/labels/map={map_name}/match={match_id}", timeout=60)
        response.raise_for_status()
        lines += [f"{f['path']}:{f['oid']}" for f in response.json() if f["path"].endswith("/poses.parquet")]
    if len(lines) != len(SHOWCASE):
        raise ValueError(f"expected a pose file for each of {len(SHOWCASE)} matches in {HF_REPO}, found {len(lines)}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


def round_file(match_id: str, map_name: str, round_idx: int, out: Path, *, base: str = BASE, source: Path | None = None) -> Path:
    """One round of one match's poses, with the map and a round key added. `source` is a local copy of the match's file."""
    source = source or _source(match_id, map_name, base)
    # `mesh_group_mask` is an unsigned 64-bit number, too big for BigQuery's whole numbers, so it is kept as text.
    return _copy(f"select '{map_name}' as map, '{match_id}/{round_idx}' as round_key, "
                 "* replace (cast(mesh_group_mask as varchar) as mesh_group_mask, cast(capture_frame_id as bigint) as capture_frame_id) "
                 f"from read_parquet('{source}', hive_partitioning=false) where round_idx = {round_idx}", out)


def load(client, workdir: Path, *, base: str = BASE, showcase: dict[str, str] | None = None, tag: str | None = None,
         workers: int = 3, warehouse=None) -> dict[str, int]:
    """`client` is the usual raw warehouse (for the load log). The poses go to their own dataset through `warehouse`."""
    showcase = SHOWCASE if showcase is None else showcase
    if warehouse is None:
        from loaders.bq import Warehouse

        warehouse = Warehouse(dataset=DATASET)
    workdir = Path(workdir)
    tag = tag or (edition() if base == BASE else "local")
    holding = f"{TABLE}__incoming_{tag}"

    ids = ", ".join(f"'{m}'" for m in showcase)
    kept = duckdb.connect().execute(
        f"select match_id, round_id from read_parquet('{base}/metadata/rounds.parquet') where match_id in ({ids})").fetchall()
    wanted = {f"{match_id}/{round_idx}": (match_id, int(round_idx)) for match_id, round_idx in kept}
    if {m for m, _ in wanted.values()} != set(showcase):
        raise ValueError("a showcase match has no rounds in the dataset's round list")

    errors: dict[str, str] = {}

    def one(key: str, source: Path) -> None:
        match_id, round_idx = wanted[key]
        file = workdir / f"poses-{match_id}-{round_idx}.parquet"
        try:
            round_file(match_id, showcase[match_id], round_idx, file, base=base, source=source)
            warehouse.load_parquet(holding, file, append=True, cluster_by=CLUSTER)
        except Exception as error:  # keep going: the check below names every round that is missing
            errors[key] = f"{type(error).__name__}: {str(error)[:200]}"
        finally:
            file.unlink(missing_ok=True)

    todo = sorted(set(wanted) - warehouse.distinct(holding, "round_key"))
    for match_id in sorted({wanted[key][0] for key in todo}):
        remote = _source(match_id, showcase[match_id], base)
        try:
            source = fetch(remote, workdir / f"poses-{match_id}.download")  # the whole file, once
        except Exception as error:
            errors[match_id] = f"{type(error).__name__}: {str(error)[:200]}"
            continue
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(lambda key: one(key, source), [k for k in todo if wanted[k][0] == match_id]))
        if str(source) != remote:
            source.unlink(missing_ok=True)

    held = warehouse.distinct(holding, "round_key")
    missing = sorted(set(wanted) - held)
    if missing:
        first = next(iter(errors.values()), "no error recorded")
        raise ValueError(f"{TABLE}: {len(missing)} of {len(wanted)} rounds not loaded ({', '.join(missing[:8])}); "
                         f"first error: {first}. Nothing was replaced. Run the load again to carry on.")
    extra = sorted(held - set(wanted))
    if extra:
        raise ValueError(f"{TABLE}: the holding table has rounds that are not wanted ({', '.join(extra[:8])}). Drop {holding} and load again.")

    warehouse.replace_with(holding, TABLE)
    for leftover in warehouse.tables_starting(f"{TABLE}__incoming_"):
        warehouse.drop(leftover)
    return {TABLE: warehouse.row_count(TABLE)}
