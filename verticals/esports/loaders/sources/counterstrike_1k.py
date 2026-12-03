"""CounterStrike-1K: professional Counter-Strike 2 matches, read from Hugging Face.

The dataset at https://huggingface.co/datasets/ArnieRamesh/CounterStrike-Dataset is mostly video. This loader takes only
the tables: the match and round lists, and for each match in the `1k` release its events, player states (64 a second)
and player actions. Video, masks, depth, poses and cameras are never downloaded.

Raw tables: `cs_matches`, `cs_rounds`, `cs_events`, `cs_states`, `cs_actions`. The three per-match tables are the
published files with `match_id` and `map` added, because in the dataset those are folder names, not columns.

Matches are downloaded a batch at a time, appended to a holding table in one load job and deleted locally, so the
8 GB never sits on disk at once and BigQuery's limit on changes to one table is not hit. If
the load stops, running it again carries on from the matches already in the holding tables, which are named after
the edition so two editions are never mixed. The live tables are
replaced only once every match in the release is present in all three.

Edition: a hash of the ids of the metadata and release files and of the release's own events, states and actions files. The repo's own commit id is
not used because it moves whenever video is added.

Licence: CC BY-NC 4.0, to the extent of the authors' rights. Counter-Strike 2 and its assets remain Valve's property.
"""

from __future__ import annotations

import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import requests

HF_REPO = "ArnieRamesh/CounterStrike-Dataset"
RELEASE = "1k"
BASE = f"https://huggingface.co/datasets/{HF_REPO}/resolve/main"
TREE = f"https://huggingface.co/api/datasets/{HF_REPO}/tree/main"
PER_MATCH = {"cs_events": "events.parquet", "cs_states": "states.parquet", "cs_actions": "actions.parquet"}
CLUSTER = ["map", "match_id", "round_idx"]
EXPECTED = {"matches": 318, "rounds": 6508, "maps": 8}
# Matches per load job. BigQuery limits how often one table can be changed, so matches go in batches.
BATCH = {"cs_events": 80, "cs_states": 8, "cs_actions": 16}
LISTED = ("metadata", f"releases/{RELEASE}", "labels")
_COUNTED = re.compile(rf"^(metadata/.*|releases/{RELEASE}/.*|labels/.*/(events|states|actions)\.parquet)$")


def list_files(session=None) -> list[dict]:
    """Every file under the folders this loader reads, with the id Hugging Face gives its contents."""
    session = session or requests.Session()
    files: list[dict] = []
    for folder in LISTED:
        url = f"{TREE}/{folder}?recursive=true"
        while url:
            response = session.get(url, timeout=60)
            response.raise_for_status()
            files += [{"path": f["path"], "oid": f["oid"]} for f in response.json() if f["type"] == "file"]
            url = response.links.get("next", {}).get("url")
    return files


def release_match_ids(base: str = BASE) -> set[str]:
    rows = duckdb.connect().execute(f"select match_id from read_parquet('{base}/releases/{RELEASE}/matches.parquet')").fetchall()
    return {row[0] for row in rows}


def edition(files: list[dict] | None = None, match_ids: set[str] | None = None) -> str:
    """A short hash of the files this loader reads. Label files of matches outside `match_ids` are left out,
    because the same folder also holds matches from larger releases still being uploaded."""
    if files is None:
        files, match_ids = list_files(), release_match_ids()

    def counted(path: str) -> bool:
        if not _COUNTED.match(path):
            return False
        found = re.search(r"/match=([^/]+)/", path)
        return match_ids is None or found is None or found.group(1) in match_ids

    lines = sorted(f"{f['path']}:{f['oid']}" for f in files if counted(f["path"]))
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


def _copy(sql: str, out: Path) -> Path:
    """Run `sql` into a parquet file, trying again when a download from the web fails."""
    out.parent.mkdir(parents=True, exist_ok=True)
    attempts = 3 if "https://" in sql else 1
    for attempt in range(attempts):
        try:
            duckdb.connect().execute(f"copy ({sql}) to '{out}' (format parquet)")
            return out
        except duckdb.IOException:
            if attempt == attempts - 1:
                raise
            time.sleep(5 * (attempt + 1))
    return out


def fetch(source: str, to: Path, session=None) -> Path:
    """A local copy of `source`. A web address is downloaded whole, in one request, to `to`; a path is used as it is.

    Reading a big remote parquet file piece by piece takes thousands of requests, and Hugging Face allows 3,000 in
    five minutes. One whole-file request avoids that. If the limit is hit anyway, this waits as long as asked.
    """
    if not source.startswith("http"):
        return Path(source)
    session = session or requests.Session()
    to.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(6):
        with session.get(source, stream=True, timeout=120) as response:
            if response.status_code == 429:
                time.sleep(int(response.headers.get("Retry-After", "300")) + 5)
                continue
            response.raise_for_status()
            with to.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=8 << 20):
                    handle.write(chunk)
        return to
    raise RuntimeError(f"still rate limited after 6 tries: {source}")


def match_file(match_id: str, map_name: str, name: str, out: Path, *, base: str = BASE) -> Path:
    """One match's file with `match_id` and `map` added as columns."""
    source = f"{base}/labels/map={map_name}/match={match_id}/{name}"
    return _copy(f"select '{match_id}' as match_id, '{map_name}' as map, * "
                 f"from read_parquet('{source}', hive_partitioning=false)", out)


def pending(all_ids: set[str], loaded: set[str]) -> list[str]:
    return sorted(all_ids - loaded)


def load(client, workdir: Path, *, base: str = BASE, expected: dict | None = EXPECTED, workers: int = 8,
         tag: str | None = None) -> dict[str, int]:
    """`tag` names the holding tables. It defaults to the edition, so a load that stopped under an older edition
    is never mixed into a newer one. Holding tables left by an older edition are dropped once this load succeeds."""
    workdir = Path(workdir)
    tag = tag or (edition() if base == BASE else "local")

    def holding(table: str) -> str:
        return f"{table}__incoming_{tag}"

    release = f"read_parquet('{base}/releases/{RELEASE}/matches.parquet')"
    matches = _copy(f"select m.*, r.split from read_parquet('{base}/metadata/matches.parquet') m "
                    f"join {release} r using (match_id)", workdir / "cs_matches.parquet")
    rounds = _copy(f"select * from read_parquet('{base}/metadata/rounds.parquet') "
                   f"where match_id in (select match_id from {release})", workdir / "cs_rounds.parquet")
    db = duckdb.connect()
    maps = dict(db.execute(f"select match_id, map from '{matches}'").fetchall())
    released = db.execute(f"select count(*) from {release}").fetchone()[0]
    round_count = db.execute(f"select count(*) from '{rounds}'").fetchone()[0]

    problems: list[str] = []
    if len(maps) != released:
        problems.append(f"the release lists {released} matches but only {len(maps)} are in the match list")
    if expected:
        found = {"matches": len(maps), "rounds": round_count, "maps": len(set(maps.values()))}
        problems += [f"expected {expected[k]} {k}, found {found[k]}" for k in expected if found[k] != expected[k]]
    if problems:
        raise ValueError("; ".join(problems))

    client.load_parquet(holding("cs_matches"), matches, append=False)
    client.load_parquet(holding("cs_rounds"), rounds, append=False)

    errors: dict[str, str] = {}

    def fetch(table: str, name: str, match_id: str) -> Path | None:
        file = workdir / f"{table}-{match_id}.parquet"
        try:
            return match_file(match_id, maps[match_id], name, file, base=base)
        except Exception as error:  # keep going: the check below names every match that is missing
            errors[f"{table}/{match_id}"] = f"{type(error).__name__}: {str(error)[:200]}"
            file.unlink(missing_ok=True)
            return None

    for table, name in PER_MATCH.items():
        todo = pending(set(maps), client.distinct(holding(table), "match_id"))
        size = BATCH[table]
        for start in range(0, len(todo), size):
            batch = todo[start:start + size]
            with ThreadPoolExecutor(max_workers=workers) as pool:
                files = [f for f in pool.map(lambda match_id: fetch(table, name, match_id), batch) if f]
            if not files:
                continue
            combined = workdir / f"{table}-batch-{start}.parquet"
            try:
                listed = ", ".join(f"'{f}'" for f in files)
                _copy(f"select * from read_parquet([{listed}], union_by_name=true)", combined)
                client.load_parquet(holding(table), combined, append=True, cluster_by=CLUSTER)
            except Exception as error:
                errors[f"{table}/batch from {batch[0]}"] = f"{type(error).__name__}: {str(error)[:200]}"
            finally:
                for file in [*files, combined]:
                    file.unlink(missing_ok=True)

    for table in PER_MATCH:
        held = client.distinct(holding(table), "match_id")
        extra = sorted(held - set(maps))
        if extra:
            raise ValueError(f"{table}: the holding table has matches that are not in the release ({', '.join(extra[:10])}). "
                             f"Nothing was replaced. Drop {holding(table)} and load again.")
        missing = pending(set(maps), held)
        if missing:
            first = next(iter(errors.values()), "no error recorded")
            raise ValueError(f"{table}: {len(missing)} matches not loaded ({', '.join(missing[:10])}); first error: {first}. "
                             f"Nothing was replaced. Run the load again to carry on.")

    tables = ["cs_matches", "cs_rounds", *PER_MATCH]
    for table in tables:
        client.replace_with(holding(table), table)
        for leftover in client.tables_starting(f"{table}__incoming_"):  # from a load under an older edition
            client.drop(leftover)
    return {table: client.row_count(table) for table in tables}
