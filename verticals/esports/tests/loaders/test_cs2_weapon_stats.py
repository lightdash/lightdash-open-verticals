"""Weapon stats loader tests against a tiny file in the game's weapons.vdata layout."""

import pytest

from loaders.sources import cs2_weapon_stats as ws


def _block(name: str, base: str, lines: str, real: bool = True) -> str:
    own = f'\t\tm_szName = "{name}"\n' if real else ""
    return f"\t{name} = \n\t{{\n\t\t_class = \"{name}\"\n\t\ttaxonomy = \n\t\t{{\n\t\t\tweapon = true\n\t\t}}\n{lines}{own}\t\t_base = \"{base}\"\n\t}}\n"


BASE = ("\tweapon_base = \n\t{\n\t\tm_nKillAward = 300\n\t\tm_nDamage = 42\n\t\tm_iMaxClip1 = 0\n\t\tm_nNumBullets = 1\n"
        "\t\tm_flArmorRatio = 1.0\n\t\tm_flHeadshotMultiplier = 4.0\n\t\tm_flCycleTime = [ 0.15, 0.3 ]\n"
        "\t\tm_flMaxSpeed = [ 1.0, 1.0 ]\n\t\tm_flRangeModifier = 0.98\n\t\tm_flPenetration = 1.0\n\t\tm_bIsFullAuto = false\n\t}\n")
RIFLE = "\trifle = \n\t{\n\t\tm_nPrice = 1000\n\t\t_base = \"weapon_base\"\n\t}\n"


def _file(*weapons: str) -> str:
    return "<!-- kv3 encoding:text -->\n{\n\tgeneric_data_type = \"CBasePlayerWeaponVData\"\n" + BASE + RIFLE + "".join(weapons) + "}\n"


def test_reads_own_settings_and_inherits_the_rest():
    text = _file(_block("weapon_ak47", "rifle", "\t\tm_nPrice = 2700\n\t\tm_nDamage = 36\n\t\tm_iMaxClip1 = 30\n\t\tm_flArmorRatio = 1.55\n"
                        "\t\tm_flMaxSpeed = [ 215.0, 215.0 ]\n\t\tm_bIsFullAuto = true\n"))
    [row] = ws.parse(text)
    named = dict(zip([c for c, _ in ws.SCHEMA], row))
    assert named["weapon_code"] == "ak47"
    assert named["price_usd"] == "2700"            # own setting beats the rifle base
    assert named["kill_award_usd"] == "300"        # inherited from weapon_base
    assert named["armour_penetration"] == "0.775"  # armour ratio halved
    assert named["max_speed"] == "215.0"           # first of the pair
    assert named["seconds_between_shots"] == "0.15"
    assert named["is_full_auto"] == "true"


def test_skips_base_blocks_that_are_not_weapons():
    text = _file(_block("weapon_rifle_base", "rifle", "", real=False), _block("weapon_awp", "rifle", "\t\tm_nKillAward = 100\n"))
    assert [r[0] for r in ws.parse(text)] == ["awp"]


def test_refuses_a_value_that_is_not_a_number():
    text = _file(_block("weapon_awp", "rifle", "\t\tm_nDamage = lots\n"))
    with pytest.raises(ValueError, match="awp, m_nDamage"):
        ws.parse(text)


def test_missing_weapons_stop_the_load():
    rows = [[code, "100", "300"] + [""] * 10 for code in ws.REQUIRED_GUNS + ws.REQUIRED_OTHER if code != "awp"]
    with pytest.raises(ValueError, match="missing weapons: \\['awp'\\]"):
        ws.check_weapons(rows)


def test_an_unpriced_gun_stops_the_load():
    rows = [[code, "0" if code == "ak47" else "100", "300"] + [""] * 10 for code in ws.REQUIRED_GUNS + ws.REQUIRED_OTHER]
    with pytest.raises(ValueError, match="no price or kill reward: \\['ak47'\\]"):
        ws.check_weapons(rows)
