"""Valve's Counter-Strike regional standings: team rankings, the matches behind them and the prize money teams won.

Valve publishes the standings it uses to invite teams to Major qualifiers in a public GitHub repository
(https://github.com/ValveSoftware/counter-strike_regional_standings). Each update, about once a month since
August 2024, adds Markdown files under `live/<year>/`:

- `standings_global_<date>.md`: every ranked roster, with its standing, points, team name and five players. The
  regional files (`standings_europe_`, `standings_americas_`, `standings_asia_`) say which region each roster is in.
- `details/<date>/<nnnn>--<team>--<players>.md`, one per roster: a table of the matches that counted towards its
  points (date, opponent, win or loss, the head-to-head adjustment) and a table of its top ten prize winnings.

The loader downloads the repository as one archive and reads the `live` folder (the `invitation` folder copies the
standings used for one Major's invitations and is left out).

Tables, all raw, one row per line as Valve wrote it:

- `valve_standings`: `snapshot_date, standing, points, team_name, roster, region, details_file`. One row per roster
  in each global standings file.
- `valve_standings_matches`: `snapshot_date, details_file, team_name, match_played, match_id, match_date, opponent,
  result, age_weight, event_weight, bounty_collected, opponent_network, lan_win, h2h_adjustment, roster`. One row per
  match in each roster's details file, so a match appears once for each ranked side and again in every later
  snapshot while it is under six months old. `match_id` is Valve's number within that snapshot only. The models keep
  each match from the first snapshot that lists it.
- `valve_standings_winnings`: `snapshot_date, details_file, team_name, event_date, age_weight, prize_usd,
  scaled_prize_usd`. A roster's ten best prize winnings in the six months before the snapshot.

Edition: the newest global standings date.

Guards: at least `MINIMUM_SNAPSHOTS` global files, every global file has at least `MINIMUM_TEAMS` rosters, every
roster links a details file that exists, every number is plain, every date parses, and no key repeats.

Licence: the repository has no licence file. Valve publishes it openly so that anyone can check and rebuild the
standings; Valve's files credit HLTV.org for the event data. Included at Lightdash's discretion, 2026-12-03, under the
showcase's rule for sources without an open licence (terms: https://github.com/ValveSoftware/counter-strike_regional_standings,
no licence stated). Credit: "Counter-Strike regional standings by Valve; event data provided by HLTV.org".
"""

from __future__ import annotations

import csv
import io
import re
import tarfile
from datetime import date
from pathlib import Path

import requests

from loaders.bq import Schema, replace_table
from loaders.checks import check_unique, number

ARCHIVE = "https://codeload.github.com/ValveSoftware/counter-strike_regional_standings/tar.gz/refs/heads/main"
TREE = "https://api.github.com/repos/ValveSoftware/counter-strike_regional_standings/git/trees/main?recursive=1"
STANDINGS, MATCHES, WINNINGS = "valve_standings", "valve_standings_matches", "valve_standings_winnings"
SCHEMAS: dict[str, Schema] = {
    STANDINGS: [
        ("snapshot_date", "DATE"), ("standing", "INT64"), ("points", "INT64"), ("team_name", "STRING"),
        ("roster", "STRING"), ("region", "STRING"), ("details_file", "STRING"),
    ],
    MATCHES: [
        ("snapshot_date", "DATE"), ("details_file", "STRING"), ("team_name", "STRING"), ("match_played", "INT64"),
        ("match_id", "INT64"), ("match_date", "DATE"), ("opponent", "STRING"), ("result", "STRING"),
        ("age_weight", "FLOAT64"), ("event_weight", "FLOAT64"), ("bounty_collected", "FLOAT64"),
        ("opponent_network", "FLOAT64"), ("lan_win", "FLOAT64"), ("h2h_adjustment", "FLOAT64"), ("roster", "STRING"),
    ],
    WINNINGS: [
        ("snapshot_date", "DATE"), ("details_file", "STRING"), ("team_name", "STRING"), ("event_date", "DATE"),
        ("age_weight", "FLOAT64"), ("prize_usd", "FLOAT64"), ("scaled_prize_usd", "FLOAT64"),
    ],
}
REGIONS = ("europe", "americas", "asia")
MINIMUM_SNAPSHOTS = 40
MINIMUM_TEAMS = 150
STANDINGS_FILE = re.compile(r"live/\d{4}/standings_(global|europe|americas|asia)_(\d{4})_(\d{2})_(\d{2})\.md$")
DETAILS_FILE = re.compile(r"live/\d{4}/details/(\d{4}_\d{2}_\d{2})/([^/]+\.md)$")
DETAILS_LINK = re.compile(r"\(details/(\d{4}_\d{2}_\d{2}/[^)]+\.md)\)")
ADJUSTED = re.compile(r"^(-?\d+(?:\.\d+)?)(?: \((-?\d+(?:\.\d+)?)\))?$")
TIMEOUT = 120


def cells(line: str) -> list[str]:
    """The cells of a Markdown table row, trimmed."""
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table_after(lines: list[str], first_heading: str) -> list[list[str]]:
    """The body rows of the first table whose header row starts with `first_heading`."""
    for i, line in enumerate(lines):
        if line.startswith("|") and cells(line)[0] == first_heading:
            body = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                body.append(cells(row))
            return body
    return []


def plain(text: str, where: str) -> str:
    """Blank for Valve's `-`; otherwise the adjusted value in brackets if there is one (`1.000 (0.814)`)."""
    text = text.strip()
    if text in ("", "-"):
        return ""
    match = ADJUSTED.fullmatch(text)
    if not match:
        raise ValueError(f"{where}: {text!r} is not a number")
    return number(match.group(2) or match.group(1), where=where)


def dollars(text: str, where: str) -> str:
    return number(text.strip().replace("$", "").replace(",", ""), where=where)


def iso(text: str, where: str) -> str:
    try:
        return date.fromisoformat(text.strip().replace("_", "-")).isoformat()
    except ValueError as error:
        raise ValueError(f"{where}: {text!r} is not a date") from error


def parse_standings(text: str, snapshot: str, where: str) -> list[list[str]]:
    """Rows of one standings file: standing, points, team name, roster and the details file it links to."""
    out = []
    for row in table_after(text.splitlines(), "Standing"):
        link = DETAILS_LINK.search(row[4] if len(row) > 4 else "")
        if not link:
            raise ValueError(f"{where}: no details link for {row[2]!r}")
        out.append([snapshot, number(row[0], where=where), number(row[1], where=where), row[2], row[3], "", link.group(1)])
    return out


def parse_details(text: str, snapshot: str, details_file: str, team: str) -> tuple[list[list[str]], list[list[str]]]:
    """The match rows and the winnings rows of one roster's details file."""
    lines = text.splitlines()
    where = details_file
    matches = []
    for row in table_after(lines, "Match Played"):
        matches.append([
            snapshot, details_file, team, number(row[0], where=where), number(row[1], where=where),
            iso(row[2], where), row[3], row[4], plain(row[5], where), plain(row[6], where), plain(row[7], where),
            plain(row[8], where), plain(row[9], where), plain(row[10], where), row[11],
        ])
    winnings = []
    for row in table_after(lines, "Event Date"):
        winnings.append([snapshot, details_file, team, iso(row[0], where), plain(row[1], where),
                         dollars(row[2], where), dollars(row[3], where)])
    return matches, winnings


def read_archive(data: bytes) -> dict[str, str]:
    """Every Markdown file under `live/`, by its path inside the repository."""
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive.getmembers():
            path = member.name.split("/", 1)[-1]
            if member.isfile() and path.startswith("live/") and path.endswith(".md"):
                files[path] = archive.extractfile(member).read().decode("utf-8")
    return files


def parse(files: dict[str, str]) -> dict[str, list[list[str]]]:
    globals_, regions = {}, {}
    for path, text in files.items():
        found = STANDINGS_FILE.search(path)
        if not found:
            continue
        kind, snapshot = found.group(1), "-".join(found.group(2, 3, 4))
        rows = parse_standings(text, snapshot, path)
        if kind == "global":
            globals_[snapshot] = rows
        else:
            for row in rows:
                regions[(snapshot, row[6])] = kind.capitalize()
    if len(globals_) < MINIMUM_SNAPSHOTS:
        raise ValueError(f"only {len(globals_)} global standings files, expected at least {MINIMUM_SNAPSHOTS}")
    details = {}
    for path, text in files.items():
        found = DETAILS_FILE.search(path)
        if found:
            details[f"{found.group(1)}/{found.group(2)}"] = text
    standings, matches, winnings = [], [], []
    for snapshot in sorted(globals_):
        rows = globals_[snapshot]
        if len(rows) < MINIMUM_TEAMS:
            raise ValueError(f"standings of {snapshot}: only {len(rows)} rosters, expected at least {MINIMUM_TEAMS}")
        for row in rows:
            row[5] = regions.get((snapshot, row[6]), "")
            if row[6] not in details:
                raise ValueError(f"standings of {snapshot}: {row[3]!r} links {row[6]}, which is not in the repository")
            found_matches, found_winnings = parse_details(details[row[6]], snapshot, row[6], row[3])
            matches += found_matches
            winnings += found_winnings
            standings.append(row)
    return {STANDINGS: standings, MATCHES: matches, WINNINGS: winnings}


def check(tables: dict[str, list[list[str]]]) -> None:
    check_unique(tables[STANDINGS], key=(0, 6), label="snapshot, roster")
    check_unique(tables[MATCHES], key=(0, 1, 4), label="snapshot, roster, match")
    # A roster can win the same amount at two events on one day, so winnings have no natural key.


def _download() -> bytes:
    response = requests.get(ARCHIVE, timeout=TIMEOUT)
    response.raise_for_status()
    return response.content


def edition() -> str:
    response = requests.get(TREE, timeout=TIMEOUT)
    response.raise_for_status()
    dates = ["-".join(m.group(2, 3, 4)) for item in response.json()["tree"]
             if (m := STANDINGS_FILE.search(item["path"])) and m.group(1) == "global"]
    if not dates:
        raise ValueError("no global standings files in the repository")
    return max(dates)


def load(client, workdir: Path) -> dict[str, int]:
    tables = parse(read_archive(_download()))
    check(tables)
    loaded = {}
    for table, rows in tables.items():
        target = Path(workdir) / f"{table}.csv"
        with target.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
        loaded[table] = replace_table(client, table, target, SCHEMAS[table])
    return loaded
