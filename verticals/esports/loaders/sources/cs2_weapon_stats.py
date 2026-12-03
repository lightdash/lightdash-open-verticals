"""Buy price, kill reward and handling of every Counter-Strike 2 weapon, from the game's own weapon file.

Counter-Strike 2 keeps each weapon's settings in `scripts/weapons.vdata`. SteamDatabase's GameTracking-CS2 project
(https://github.com/SteamDatabase/GameTracking-CS2) commits a copy of the game's files after every update, so this
loader reads that copy. The file is a list of blocks, one per weapon (`weapon_ak47 = { ... }`), plus shared base
blocks (`rifle`, `weapon_base`) that a weapon names in `_base` and inherits any setting it does not set itself.

Raw columns: `weapon_code, price_usd, kill_award_usd, damage, armour_penetration, headshot_multiplier, clip_size,
bullets_per_shot, seconds_between_shots, max_speed, range_modifier, wall_penetration, is_full_auto`. One row per weapon.
`weapon_code` drops the `weapon_` prefix, so it matches the dataset's own weapon codes (`ak47`, `m4a1_silencer`).
`armour_penetration` is the game's armour ratio halved, the share of damage that still gets through armour, as the
game works it out. Blank where the game sets no value (a knife has no price or clip).

Edition: a short fingerprint of the file, so a load happens whenever a game update changes a weapon.

Guards: the weapons the models name must all be there, every gun must have a price and a kill reward, every value
must be a plain number, and no weapon may appear twice.

Licence: the figures are facts read from Valve's game files; Counter-Strike 2 and its files remain Valve's property.
The numbers are the current game's, so a weapon whose price changed in an update after a match shows today's price.
"""

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number

URL = "https://raw.githubusercontent.com/SteamDatabase/GameTracking-CS2/master/game/csgo/pak01_dir/scripts/weapons.vdata"
TABLE = "cs2_weapon_stats"
SCHEMA: Schema = [
    ("weapon_code", "STRING"), ("price_usd", "INT64"), ("kill_award_usd", "INT64"), ("damage", "INT64"),
    ("armour_penetration", "FLOAT64"), ("headshot_multiplier", "FLOAT64"), ("clip_size", "INT64"),
    ("bullets_per_shot", "INT64"), ("seconds_between_shots", "FLOAT64"), ("max_speed", "FLOAT64"),
    ("range_modifier", "FLOAT64"), ("wall_penetration", "FLOAT64"), ("is_full_auto", "BOOL"),
]
# raw column: the game's setting
SETTINGS = {
    "price_usd": "m_nPrice", "kill_award_usd": "m_nKillAward", "damage": "m_nDamage",
    "armour_penetration": "m_flArmorRatio", "headshot_multiplier": "m_flHeadshotMultiplier", "clip_size": "m_iMaxClip1",
    "bullets_per_shot": "m_nNumBullets", "seconds_between_shots": "m_flCycleTime", "max_speed": "m_flMaxSpeed",
    "range_modifier": "m_flRangeModifier", "wall_penetration": "m_flPenetration", "is_full_auto": "m_bIsFullAuto",
}
# Guns the models and charts rely on. Each must have a price and a kill reward.
REQUIRED_GUNS = ("ak47", "m4a1", "m4a1_silencer", "awp", "deagle", "glock", "usp_silencer", "mac10", "mp9", "p90",
                 "famas", "galilar", "ssg08", "xm1014", "nova", "mag7", "negev", "m249")
REQUIRED_OTHER = ("knife", "hegrenade", "flashbang", "smokegrenade", "molotov", "incgrenade", "taser")
BLOCK = re.compile(r"^\t([A-Za-z0-9_]+) = *\n\t\{\n(.*?)^\t\}", re.S | re.M)
SETTING = re.compile(r"^\t\t([A-Za-z0-9_]+) = (.+?)\s*$", re.M)
FIRST_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
TIMEOUT = 60


def blocks(text: str) -> dict[str, dict[str, str]]:
    """Each top-level block's own settings (one tab deep; nested groups such as sounds are skipped)."""
    return {name: dict(SETTING.findall(body)) for name, body in BLOCK.findall(text)}


def resolve(name: str, found: dict[str, dict[str, str]]) -> dict[str, str]:
    """A block's settings with anything it leaves out filled from its `_base` chain."""
    settings: dict[str, str] = {}
    seen = set()
    while name and name not in seen:
        seen.add(name)
        own = found.get(name, {})
        for key, value in own.items():
            settings.setdefault(key, value)
        name = own.get("_base", "").strip('"')
    return settings


def value(raw: str | None, column: str, where: str) -> str:
    """The game writes some settings as a pair for the two fire modes (`[ 215.0, 215.0 ]`); the first is kept."""
    if raw is None:
        return ""
    raw = raw.strip().strip('"')
    if column == "is_full_auto":
        if raw not in ("true", "false"):
            raise ValueError(f"{where}: {raw!r} is not true or false")
        return raw
    match = FIRST_NUMBER.search(raw)
    if not match:
        raise ValueError(f"{where}: {raw!r} is not a number")
    text = match.group(0)
    if column == "armour_penetration":
        text = f"{float(text) / 2:g}"
    return number(text, where=where)


def parse(text: str) -> list[list[str]]:
    found = blocks(text)
    out = []
    for name in found:
        if not name.startswith("weapon_") or name == "weapon_base":
            continue
        settings = resolve(name, found)
        if settings.get("m_szName", "").strip('"') != name:
            continue  # a shared base block, not a weapon you can hold
        code = name.removeprefix("weapon_")
        row = [code] + [value(settings.get(setting), column, f"{code}, {setting}") for column, setting in SETTINGS.items()]
        out.append(row)
    return out


def check_weapons(rows: list[list[str]]) -> None:
    by_code = {row[0]: row for row in rows}
    missing = [c for c in REQUIRED_GUNS + REQUIRED_OTHER if c not in by_code]
    if missing:
        raise ValueError(f"missing weapons: {missing}")
    unpriced = [c for c in REQUIRED_GUNS if not by_code[c][1] or by_code[c][1] == "0" or not by_code[c][2]]
    if unpriced:
        raise ValueError(f"guns with no price or kill reward: {unpriced}")


def _download() -> str:
    response = requests.get(URL, timeout=TIMEOUT)
    response.raise_for_status()
    return response.text


def edition() -> str:
    return hashlib.sha256(_download().encode()).hexdigest()[:12]


def load(client, workdir: Path) -> dict[str, int]:
    rows = parse(_download())
    check_unique(rows, key=(0,), label="weapon code")
    check_weapons(rows)
    target = Path(workdir) / f"{TABLE}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    return {TABLE: replace_table(client, TABLE, target, SCHEMA)}
