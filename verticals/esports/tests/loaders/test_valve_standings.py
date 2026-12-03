"""Valve regional standings loader tests against tiny files in the repository's Markdown layout."""

import io
import tarfile

import pytest

from loaders.sources import valve_standings as vs

GLOBAL = """### Standings as of 2026_11_02<br />

| Standing | Points | Team Name | Roster | |
| :- | -: | :- | :- | :- |
| 1        |   1960 | MOUZ      | PR, Spinx, torzsi, xelex, xertioN | [details](details/2026_11_02/0001--mouz--pr.md) |
| 2        |   1922 | Vitality  | flameZ, jL, mezii, ropz, ZywOo    | [details](details/2026_11_02/0002--vitality--flamez.md) |

_Event data for Regional Standings provided by HLTV.org_<br />
"""
EUROPE = GLOBAL.replace("Standings as of", "Europe standings as of")
DETAILS = """### Roster Details<br />
| Match Played | Match ID | Date       | Opponent | W/L | Age Weight | Event Weight | Bounty Collected | Opponent Network | LAN Wins  | H2H Adj. | Roster |
| -: | -: | :- | :- | :- | :- | :- | :- | :- | :- | -: | :- |
|           49 |       59 | 2026-10-31 | Vitality | W   | 1.000      | 1.000        | 1.000 (0.814)    | 0.435 (0.435)    | 1 (1.000) |    14.70 | PR, Spinx |
|           48 |       79 | 2026-10-30 | FURIA    | L   | 1.000      | -            | -                | -                | -         |   -18.30 | PR, Spinx |

Top ten winnings for this roster:<br />

| Event Date | Age Weight | Prize Winnings | Scaled Winnings |
| :- | -: | :- | :- |
| 2026-10-31 |      1.000 | $137,500.00    | $137,500.00     |
"""


def _files(snapshots=("2026_11_02",)):
    files = {}
    for snap in snapshots:
        year = snap[:4]
        files[f"live/{year}/standings_global_{snap}.md"] = GLOBAL.replace("2026_11_02", snap)
        files[f"live/{year}/standings_europe_{snap}.md"] = EUROPE.replace("2026_11_02", snap)
        for name in ("0001--mouz--pr.md", "0002--vitality--flamez.md"):
            files[f"live/{year}/details/{snap}/{name}"] = DETAILS
    return files


def test_reads_standings_matches_and_winnings(monkeypatch):
    monkeypatch.setattr(vs, "MINIMUM_SNAPSHOTS", 1)
    monkeypatch.setattr(vs, "MINIMUM_TEAMS", 2)
    tables = vs.parse(_files())
    assert tables[vs.STANDINGS][0] == ["2026-11-02", "1", "1960", "MOUZ", "PR, Spinx, torzsi, xelex, xertioN", "Europe",
                                       "2026_11_02/0001--mouz--pr.md"]
    first = tables[vs.MATCHES][0]
    assert first[3:9] == ["49", "59", "2026-10-31", "Vitality", "W", "1.000"]
    assert first[10] == "0.814"  # the adjusted value in brackets is kept
    assert first[12] == "1.000"
    assert tables[vs.MATCHES][1][9:13] == ["", "", "", ""]  # Valve's "-" is blank
    assert tables[vs.WINNINGS][0][3:] == ["2026-10-31", "1.000", "137500.00", "137500.00"]
    vs.check(tables)


def test_too_few_snapshots_stop_the_load():
    with pytest.raises(ValueError, match="only 1 global standings files"):
        vs.parse(_files())


def test_a_missing_details_file_stops_the_load(monkeypatch):
    monkeypatch.setattr(vs, "MINIMUM_SNAPSHOTS", 1)
    monkeypatch.setattr(vs, "MINIMUM_TEAMS", 2)
    files = _files()
    del files["live/2026/details/2026_11_02/0002--vitality--flamez.md"]
    with pytest.raises(ValueError, match="Vitality"):
        vs.parse(files)


def test_a_value_that_is_not_a_number_stops_the_load():
    with pytest.raises(ValueError, match="lots"):
        vs.plain("lots", "here")


def test_reads_only_the_live_folder_from_the_archive():
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for path in ("repo-main/live/2026/standings_global_2026_11_02.md", "repo-main/invitation/2026/standings_global_2026_11_02.md"):
            body = GLOBAL.encode()
            info = tarfile.TarInfo(path)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
    assert list(vs.read_archive(data.getvalue())) == ["live/2026/standings_global_2026_11_02.md"]
