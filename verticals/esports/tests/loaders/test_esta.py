"""ESTA loader tests against a tiny demo in awpy 1.x's JSON layout."""

import json
import lzma

import pytest

from loaders.sources import esta


def _player(*classes):
    return {"inventory": [{"weaponName": c, "weaponClass": c} for c in classes]}


def _round(num, winner="CT", warmup=False):
    return {
        "roundNum": num, "isWarmup": warmup, "freezeTimeEndTick": 100, "tScore": num - 1, "ctScore": 0,
        "endTScore": num - 1, "endCTScore": 1, "tTeam": "Astralis", "ctTeam": "BIG", "winningSide": winner,
        "roundEndReason": "CTWin", "bombPlantTick": None, "tFreezeTimeEndEqVal": 4000, "ctFreezeTimeEndEqVal": 20000,
        "tRoundSpendMoney": 3000, "ctRoundSpendMoney": 19000, "tBuyType": "Full Eco", "ctBuyType": "Full Buy",
        "frames": [
            {"tick": 50, "t": {"players": [_player("Rifle")] * 5}, "ct": {"players": []}},
            {"tick": 101, "t": {"players": [_player("Pistols")] * 4 + [_player("SMG")]},
             "ct": {"players": [_player("Rifle", "Pistols")] * 4 + [_player("Heavy")]}},
        ],
        "kills": [{"tick": 300, "seconds": 2.5, "attackerName": "k1to", "attackerTeam": "BIG", "attackerSide": "CT",
                   "victimName": "Xyp9x", "victimTeam": "Astralis", "victimSide": "T", "weapon": "AK-47",
                   "weaponClass": "Rifle", "isHeadshot": True, "isFirstKill": True, "isWallbang": False,
                   "thruSmoke": False, "isTrade": False, "distance": 812.5}],
    }


DEMO = {"demoId": "d1", "matchId": "m1", "competitionName": "IEM Katowice 2022", "matchDate": 1644946200000,
        "matchName": "astralis-vs-big", "mapName": "de_overpass", "hltvUrl": "https://www.hltv.org/matches/1",
        "gameRounds": [_round(0, warmup=True), _round(1), _round(2, winner="T")]}


def test_reads_a_match_its_rounds_and_kills():
    match, rounds, kills, unknown = esta.parse(DEMO, "lan")
    assert match == ["d1", "lan", "m1", "IEM Katowice 2022", "2022-02-15", "astralis-vs-big", "de_overpass",
                     "https://www.hltv.org/matches/1"]
    assert [r[1] for r in rounds] == ["1", "2"]  # the warm-up round is left out
    assert rounds[0][17:] == ["5", "5", "1", "5"]  # first frame after buy time: one T with an SMG, all five CTs armed
    assert rounds[0][10] == "false"
    assert kills[0][10:14] == ["AK-47", "Rifle", "true", "true"]
    assert unknown == 0


def test_a_strange_winning_side_stops_the_load():
    demo = json.loads(json.dumps(DEMO))
    demo["gameRounds"][1]["winningSide"] = "Spectator"
    with pytest.raises(ValueError, match="winning side"):
        esta.parse(demo, "lan")


def test_reads_the_compressed_file(tmp_path):
    file = tmp_path / "d1.json.xz"
    with lzma.open(file, "wt") as handle:
        json.dump(DEMO, handle)
    match, rounds, _, _ = esta.read("data/online/d1.json.xz", file)
    assert match[1] == "online" and len(rounds) == 2


def test_too_few_demos_stop_the_load(tmp_path):
    with pytest.raises(ValueError, match="only 1 parsed demos"):
        esta.tables(["data/lan/d1.json.xz"], tmp_path)


def test_a_round_with_no_winner_is_left_out_and_counted():
    demo = json.loads(json.dumps(DEMO))
    demo["gameRounds"][1]["winningSide"] = "Unknown"
    _, rounds, kills, unknown = esta.parse(demo, "lan")
    assert [r[1] for r in rounds] == ["2"] and unknown == 1
    assert {k[1] for k in kills} == {"2"}


def test_too_many_rounds_with_no_winner_stop_the_load():
    found = {esta.MATCHES: [], esta.ROUNDS: [["d", str(i)] for i in range(98)], esta.KILLS: []}
    with pytest.raises(ValueError, match="have no winner"):
        esta.check(found, unknown=2)
