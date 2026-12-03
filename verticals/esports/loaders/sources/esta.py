"""Esports Trajectories and Actions (ESTA): 1,558 parsed professional CS:GO matches from 2021 and 2022, with team names.

ESTA (https://github.com/pnxenopoulos/esta) is Peter Xenopoulos's set of professional Counter-Strike: Global Offensive
demos parsed with awpy 1.x: 680 LAN matches (July 2021 to May 2022) and 878 online matches (January 2021 to May
2022) from well-known tournaments. Each match is one `.json.xz` file under `data/lan/` or `data/online/` with the
tournament, date, map and every round's teams, money, buys and kills. It is the older game (CS:GO, first to 16
rounds) and the teams are named, where CounterStrike-1K is Counter-Strike 2 (first to 13) and anonymous, so the two
compare on map, side, buy and weapon.

The loader reads each file once and keeps three summaries; the per-tick frames and other actions are not loaded.

- `esta_matches`: `demo_id, subset, match_id, competition_name, match_date, match_name, map_name, hltv_url`.
  One row per file.
- `esta_rounds`: `demo_id, round_num, t_score, ct_score, end_t_score, end_ct_score, t_team, ct_team, winning_side,
  round_end_reason, bomb_planted, t_equipment_value, ct_equipment_value, t_spend, ct_spend, t_buy_type_awpy,
  ct_buy_type_awpy, t_players, ct_players, t_primary_weapons, ct_primary_weapons`. One row per round that is not
  warm-up and has a winner (awpy marks a few rounds cut short by a restart as `Unknown`; those are left out, at most
  `MAX_UNKNOWN_SHARE` of rounds). The `_primary_weapons` columns count each side's players holding a rifle, sniper rifle, SMG, shotgun or
  machine gun in the first frame after buy time ends, the same rule the CounterStrike-1K models use for buy type.
  The `_awpy` buy types are awpy's own labels (HLTV style), kept for reference.
- `esta_kills`: `demo_id, round_num, tick, seconds, attacker_name, attacker_team, attacker_side, victim_name,
  victim_team, victim_side, weapon, weapon_class, is_headshot, is_first_kill, is_wallbang, is_through_smoke,
  is_trade, distance`. One row per kill in those rounds.

Edition: the commit of the repository's main branch. The dataset has not changed since 2022.

Guards: at least `MINIMUM_MATCHES` files, each with a map, a date and at least one round; no demo, round or kill
repeats; every side is T or CT.

Licence: Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0). Included at Lightdash's discretion, 2026-12-03
(licence: https://creativecommons.org/licenses/by-sa/4.0/; terms: https://github.com/pnxenopoulos/esta). ShareAlike
means anything we publish that adapts this data (the tables and charts built from it) must be offered under the same
licence. Credit: "ESTA (Esports Trajectories and Actions) by Peter Xenopoulos and contributors, CC BY-SA 4.0".
The demos were listed from HLTV.org.
"""

from __future__ import annotations

import csv
import json
import lzma
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique

REPO = "pnxenopoulos/esta"
TREE = f"https://api.github.com/repos/{REPO}/git/trees/main?recursive=1"
COMMIT = f"https://api.github.com/repos/{REPO}/commits/main"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"
MATCHES, ROUNDS, KILLS = "esta_matches", "esta_rounds", "esta_kills"
SCHEMAS: dict[str, Schema] = {
    MATCHES: [
        ("demo_id", "STRING"), ("subset", "STRING"), ("match_id", "STRING"), ("competition_name", "STRING"),
        ("match_date", "DATE"), ("match_name", "STRING"), ("map_name", "STRING"), ("hltv_url", "STRING"),
    ],
    ROUNDS: [
        ("demo_id", "STRING"), ("round_num", "INT64"), ("t_score", "INT64"), ("ct_score", "INT64"),
        ("end_t_score", "INT64"), ("end_ct_score", "INT64"), ("t_team", "STRING"), ("ct_team", "STRING"),
        ("winning_side", "STRING"), ("round_end_reason", "STRING"), ("bomb_planted", "BOOL"),
        ("t_equipment_value", "INT64"), ("ct_equipment_value", "INT64"), ("t_spend", "INT64"), ("ct_spend", "INT64"),
        ("t_buy_type_awpy", "STRING"), ("ct_buy_type_awpy", "STRING"), ("t_players", "INT64"), ("ct_players", "INT64"),
        ("t_primary_weapons", "INT64"), ("ct_primary_weapons", "INT64"),
    ],
    KILLS: [
        ("demo_id", "STRING"), ("round_num", "INT64"), ("tick", "INT64"), ("seconds", "FLOAT64"),
        ("attacker_name", "STRING"), ("attacker_team", "STRING"), ("attacker_side", "STRING"),
        ("victim_name", "STRING"), ("victim_team", "STRING"), ("victim_side", "STRING"), ("weapon", "STRING"),
        ("weapon_class", "STRING"), ("is_headshot", "BOOL"), ("is_first_kill", "BOOL"), ("is_wallbang", "BOOL"),
        ("is_through_smoke", "BOOL"), ("is_trade", "BOOL"), ("distance", "FLOAT64"),
    ],
}
PRIMARY_CLASSES = {"Rifle", "SMG", "Heavy"}  # awpy 1.x puts sniper rifles under Rifle and shotguns and machine guns under Heavy
SIDES = {"T", "CT"}
MINIMUM_MATCHES = 1500
MAX_UNKNOWN_SHARE = 0.01
WORKERS = 8
TIMEOUT = 120


def _text(value) -> str:
    return "" if value is None else str(value)


def _flag(value) -> str:
    return "true" if value else "false"


def primary_weapons(round_: dict, side: str) -> tuple[int, int]:
    """Players on `side` and how many held a main weapon in the first frame after buy time ended."""
    frames = [f for f in round_.get("frames") or [] if f["tick"] >= round_["freezeTimeEndTick"]]
    if not frames:
        return 0, 0
    players = frames[0][side.lower()]["players"] or []
    holding = sum(1 for p in players if any(item.get("weaponClass") in PRIMARY_CLASSES for item in p.get("inventory") or []))
    return len(players), holding


def parse(demo: dict, subset: str) -> tuple[list[str], list[list[str]], list[list[str]], int]:
    """The match row, its round rows and kill rows, and how many rounds were left out for having no winner."""
    demo_id = demo["demoId"]
    played = datetime.fromtimestamp(demo["matchDate"] / 1000, tz=timezone.utc).date().isoformat()
    match = [demo_id, subset, _text(demo.get("matchId")), _text(demo.get("competitionName")), played,
             _text(demo.get("matchName")), demo["mapName"], _text(demo.get("hltvUrl"))]
    rounds, kills, unknown = [], [], 0
    for r in demo.get("gameRounds") or []:
        if r.get("isWarmup"):
            continue
        if r["winningSide"] not in SIDES:
            if r["winningSide"] != "Unknown":
                raise ValueError(f"{demo_id} round {r['roundNum']}: winning side {r['winningSide']!r}")
            unknown += 1
            continue  # awpy could not tell who won (a round cut short by a restart or a technical pause)
        t_players, t_primary = primary_weapons(r, "T")
        ct_players, ct_primary = primary_weapons(r, "CT")
        rounds.append([
            demo_id, str(r["roundNum"]), str(r["tScore"]), str(r["ctScore"]), str(r["endTScore"]), str(r["endCTScore"]),
            _text(r.get("tTeam")), _text(r.get("ctTeam")), r["winningSide"], _text(r.get("roundEndReason")),
            _flag(r.get("bombPlantTick")), _text(r.get("tFreezeTimeEndEqVal")), _text(r.get("ctFreezeTimeEndEqVal")),
            _text(r.get("tRoundSpendMoney")), _text(r.get("ctRoundSpendMoney")), _text(r.get("tBuyType")),
            _text(r.get("ctBuyType")), str(t_players), str(ct_players), str(t_primary), str(ct_primary),
        ])
        for k in r.get("kills") or []:
            if k.get("attackerSide") not in SIDES | {None} or k.get("victimSide") not in SIDES:
                raise ValueError(f"{demo_id} round {r['roundNum']}: kill with sides {k.get('attackerSide')!r}, {k.get('victimSide')!r}")
            kills.append([
                demo_id, str(r["roundNum"]), str(k["tick"]), _text(k.get("seconds")), _text(k.get("attackerName")),
                _text(k.get("attackerTeam")), _text(k.get("attackerSide")), _text(k.get("victimName")),
                _text(k.get("victimTeam")), _text(k.get("victimSide")), _text(k.get("weapon")),
                _text(k.get("weaponClass")), _flag(k.get("isHeadshot")), _flag(k.get("isFirstKill")),
                _flag(k.get("isWallbang")), _flag(k.get("thruSmoke")), _flag(k.get("isTrade")), _text(k.get("distance")),
            ])
    if not rounds:
        raise ValueError(f"{demo_id}: no rounds")
    return match, rounds, kills, unknown


def files() -> list[str]:
    """Paths of every parsed demo in the repository."""
    response = requests.get(TREE, timeout=TIMEOUT)
    response.raise_for_status()
    return sorted(item["path"] for item in response.json()["tree"]
                  if item["path"].startswith(("data/lan/", "data/online/")) and item["path"].endswith(".json.xz"))


def _fetch(path: str, workdir: Path) -> Path:
    target = workdir / path.replace("/", "_")
    with requests.get(RAW + path, timeout=TIMEOUT, stream=True) as response:
        response.raise_for_status()
        with target.open("wb") as handle:
            for chunk in response.iter_content(1 << 20):
                handle.write(chunk)
    return target


def read(path: str, file: Path) -> tuple[list[str], list[list[str]], list[list[str]], int]:
    with lzma.open(file) as handle:
        demo = json.load(handle)
    return parse(demo, path.split("/")[1])


def tables(paths: list[str], workdir: Path, fetch=_fetch) -> tuple[dict[str, list[list[str]]], int]:
    if len(paths) < MINIMUM_MATCHES:
        raise ValueError(f"only {len(paths)} parsed demos, expected at least {MINIMUM_MATCHES}")
    out = {MATCHES: [], ROUNDS: [], KILLS: []}
    unknown = 0

    def one(path: str):
        file = fetch(path, workdir)
        try:
            return read(path, file)
        finally:
            if file.parent == workdir:
                file.unlink(missing_ok=True)

    with ThreadPoolExecutor(WORKERS) as pool:
        for match, rounds, kills, skipped in pool.map(one, paths):
            out[MATCHES].append(match)
            out[ROUNDS] += rounds
            out[KILLS] += kills
            unknown += skipped
    return out, unknown


def check(found: dict[str, list[list[str]]], unknown: int = 0) -> None:
    total = len(found[ROUNDS]) + unknown
    if total and unknown / total > MAX_UNKNOWN_SHARE:
        raise ValueError(f"{unknown} of {total} rounds have no winner, more than {MAX_UNKNOWN_SHARE:.0%}")
    check_unique(found[MATCHES], key=(0,), label="demo")
    check_unique(found[ROUNDS], key=(0, 1), label="demo, round")
    check_unique(found[KILLS], key=(0, 1, 2, 4, 7), label="demo, round, tick, attacker, victim")


def edition() -> str:
    response = requests.get(COMMIT, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()["sha"][:12]


def load(client, workdir: Path, fetch=_fetch) -> dict[str, int]:
    workdir = Path(workdir)
    found, unknown = tables(files(), workdir, fetch)
    check(found, unknown)
    loaded = {}
    for table, rows in found.items():
        target = workdir / f"{table}.csv"
        with target.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
        loaded[table] = replace_table(client, table, target, SCHEMAS[table])
    return loaded
