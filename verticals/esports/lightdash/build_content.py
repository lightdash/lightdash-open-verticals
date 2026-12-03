"""Writes every chart, dashboard and space file in this folder. Change this script, not the files.

Run: uv run python lightdash/build_content.py
"""
import pathlib
import uuid

import yaml

OUT = pathlib.Path(__file__).resolve().parent
SPACE = "esports"
T_COLOUR, CT_COLOUR, INK = "#e0a030", "#4f8fd6", "#2b2d42"
SIDES = f"Attackers (T)=attackers={T_COLOUR}; Defenders (CT)=defenders={CT_COLOUR}"
BUYS = "Pistol round=pistol=#9aa0a6; Saving (pistols only)=saving=#d1495b; Partial buy=partial=#edae49; Full buy=full=#2e8b57"
BUY_ORDER = "Pistol round,Saving (pistols only),Partial buy,Full buy"
ENDINGS = (f"Attackers eliminated=attackers={CT_COLOUR}; Bomb defused=bomb defused=#8fb8e8; Time ran out=time=#c9d6e8; "
           f"Defenders eliminated=defenders={T_COLOUR}; Bomb exploded=bomb exploded=#f0cf8e")
TABLES = {}  # chart slug -> explore, used to point the map filter at each tile


def fid(seed): return str(uuid.uuid5(uuid.NAMESPACE_URL, "esports/" + seed))


def flt(slug, rules):
    if not rules: return {}
    out = [{"id": fid(f"{slug}/{i}"), "operator": op, "target": {"fieldId": field}, "values": values}
           for i, (field, op, values) in enumerate(rules)]
    return {"dimensions": {"and": out, "id": fid(slug)}}


def chart(slug, name, desc, table, dims, metrics, config, dash, rules=(), sorts=(), limit=500):
    TABLES[slug] = table
    doc = {
        "chartConfig": config, "contentType": "chart", "dashboardSlug": dash, "description": desc,
        "metricQuery": {"additionalMetrics": [], "customDimensions": [], "dimensions": dims, "exploreName": table,
                        "filters": flt(slug, rules), "limit": limit, "metricOverrides": {}, "metrics": metrics,
                        "sorts": [{"descending": d, "fieldId": f} for f, d in sorts], "tableCalculations": [],
                        "timezone": "project_timezone"},
        "name": name, "slug": slug, "spaceSlug": SPACE, "tableConfig": {"columnOrder": dims + metrics},
        "tableName": table, "verification": None, "version": 1}
    (OUT / "charts" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


def cart(x, m, split=None, **opts):
    fm = {"x": x}
    for i, f in enumerate(m if isinstance(m, list) else [m], start=1): fm[f"m{i}"] = f
    if split: fm["splitBy"] = split
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "customizable-cartesian-chart",
                                                 "fieldMapping": fm, "optionValues": opts}}


def headline(value, label, color=INK, **extra):
    opts = {"label": label, "labelTransform": "none", "showCardBorder": False, "showCardShadow": False,
            "showComparison": False, "valueColor": color}
    opts.update(extra)
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "big-number-with-sparkline-trend",
                                                 "fieldMapping": {"value": value}, "optionValues": opts}}


def table(columns):
    return {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in columns.items()},
                                         "hideRowNumbers": True, "showColumnCalculation": False, "showTableNames": False}}


R, RS, K, G, C = "fct_rounds_", "fct_round_sides_", "fct_kills_", "fct_grenades_", "fct_map_cells_"
D1, D2, D3, D4 = "how-rounds-are-won", "economy-and-buys", "weapons-and-utility", "about-the-data"
SIDE_NOTE = "Attackers (T) have to plant a bomb at one of two sites; defenders (CT) have to stop them. Teams swap sides at half time."

# ---------- Dashboard 1: how rounds are won ----------
chart("rounds-headline", "Rounds in the dataset",
      "Every round here was played by professional teams and kept by the dataset's author. Changes with the map chosen at the top.",
      "fct_rounds", [], [R + "rounds"], headline(R + "rounds", "Professional rounds"), D1)
chart("defenders-win-rate-headline", "Share of rounds won by the defenders",
      "How often the defending side (CT) wins a round. " + SIDE_NOTE + " A figure above 50% means the map favours defending.",
      "fct_rounds", [], [R + "ct_win_rate"], headline(R + "ct_win_rate", "Rounds won by defenders", color=CT_COLOUR), D1)
chart("first-kill-win-rate-headline", "Win rate of the side that gets the first kill",
      "How often the side that kills first goes on to win the round. After the first kill it is five players against four.",
      "fct_rounds", [], [R + "opening_kill_side_win_rate"], headline(R + "opening_kill_side_win_rate", "Won by the side with the first kill", color="#2e8b57"), D1)
chart("round-length-headline", "Average round length",
      "Average seconds from the moment players can move to the moment the round is decided. A round can last at most 1 minute 55 seconds, plus 40 seconds if the bomb is planted.",
      "fct_rounds", [], [R + "average_round_seconds"], headline(R + "average_round_seconds", "Seconds in an average round", color="#6a4ce2"), D1)
chart("win-rate-by-side-and-map", "Which side each map favours",
      "Share of rounds each side wins on each map. " + SIDE_NOTE + " The line marks an even split.",
      "fct_round_sides", [RS + "map_name", RS + "side_label"], [RS + "win_rate"],
      cart(RS + "map_name", RS + "win_rate", RS + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES,
           xAxisType="category", xName="", yName="Share of rounds won", m1Name="Win rate", markLineType="custom", markLineValue="0.5", markLineStyle="dashed", markLineLabel="none", barBorderRadius=4),
      D1, sorts=[(RS + "map_name", False)])
chart("how-rounds-end", "How rounds end",
      "A round ends when one side is wiped out, the bomb explodes (attackers win), the bomb is defused (defenders win) or time runs out before a plant (defenders win).",
      "fct_rounds", [R + "end_reason"], [R + "rounds"],
      cart(R + "end_reason", R + "rounds", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=INK, m1Name="Rounds", xAxisType="category", xName="", yName="Rounds", barBorderRadius=4),
      D1, sorts=[(R + "rounds", True)])
chart("win-rate-with-first-kill", "How much the first kill is worth, by side",
      "Share of rounds won by a side when it gets the round's first kill, on each map. " + SIDE_NOTE,
      "fct_round_sides", [RS + "map_name", RS + "side_label"], [RS + "win_rate"],
      cart(RS + "map_name", RS + "win_rate", RS + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES,
           xAxisType="category", xName="", yName="Share of rounds won after the first kill", m1Name="Win rate", yRange="includeZero", barBorderRadius=4),
      D1, rules=[(RS + "got_opening_kill", "equals", [True])], sorts=[(RS + "map_name", False)])
chart("players-left-for-the-winners", "How many players the winning side has left",
      "Rounds counted by how many of the winning side's five players were still alive when the round was decided. Zero means the last attacker died but the planted bomb still went off.",
      "fct_round_sides", [RS + "players_alive_at_end", RS + "side_label"], [RS + "side_rounds"],
      cart(RS + "players_alive_at_end", RS + "side_rounds", RS + "side_label", seriesType="bar", stack="normal", showLegend=True, legendPosition="top", splitColorGroups=SIDES,
           xAxisType="category", xName="Winners still alive", yName="Rounds", m1Name="Rounds"),
      D1, rules=[(RS + "won_round", "equals", [True])], sorts=[(RS + "players_alive_at_end", False)])
chart("round-length-by-ending", "How long rounds last, by how they end",
      "Rounds grouped into ten-second bands by length (30 means 30 to 39 seconds), coloured by how the round ended: blues are wins for the defenders, golds for the attackers. Bomb rounds run longer because the bomb takes 40 seconds to go off.",
      "fct_rounds", [R + "round_seconds_band", R + "end_reason"], [R + "rounds"],
      cart(R + "round_seconds_band", R + "rounds", R + "end_reason", seriesType="bar", stack="normal", showLegend=True, legendPosition="top", xAxisType="category", splitColorGroups=ENDINGS,
           xName="Round length in seconds (ten-second bands)", yName="Rounds", m1Name="Rounds"),
      D1, sorts=[(R + "round_seconds_band", False)], limit=1000)
chart("where-kills-happen-on-mirage", "Where kills are made on Mirage, seen from above",
      "Each dot is a square about 1.2 metres across a player stood in when making a kill, coloured by the side that made it. Together the dots trace the map: its two bomb sites, the middle and the corridors between. Mirage is shown as one example; this tile does not change with the map filter.",
      "fct_map_cells", [C + "plot_x", C + "side_label"], [C + "y_position"],
      cart(C + "plot_x", C + "y_position", C + "side_label", seriesType="scatter", showLegend=True, legendPosition="top", splitColorGroups=SIDES, xAxisType="value",
           xName="West to east", yName="South to north", m1Name="Position", showSplitLines=False, symbolSize=5),
      D1, rules=[(C + "map_name", "equals", ["Mirage"]), (C + "kills", "greaterThanOrEqual", [1])], limit=5000)
chart("where-players-die-on-mirage", "The most dangerous places on Mirage",
      "Kills counted by the map's own name for the place where the victim died. Bombsite A and Bombsite B are the two places the bomb can be planted. This tile does not change with the map filter.",
      "fct_kills", [K + "victim_area"], [K + "kills"],
      cart(K + "victim_area", K + "kills", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color="#d1495b", m1Name="Deaths", xAxisType="category", xName="", yName="Players killed there", barBorderRadius=4),
      D1, rules=[(K + "map_name", "equals", ["Mirage"]), (K + "victim_area", "notNull", [])], sorts=[(K + "kills", True)], limit=12)

# ---------- Dashboard 2: economy and buys ----------
BUY_NOTE = ("Players earn money each round and spend it on weapons before the round starts. A full buy means four or five of the side's players hold a main weapon (a rifle, sniper rifle or SMG). "
            "Saving means at most one does: the side keeps its money for a later round. A pistol round is the first round of each half, when nobody can afford more.")
def matchup(slug, name, desc, mine, theirs, label, color):
    chart(slug, name, desc, "fct_round_sides", [], [RS + "win_rate"], headline(RS + "win_rate", label, color=color), D2,
          rules=[(RS + "buy_type", "equals", [mine]), (RS + "opponent_buy_type", "equals", [theirs])])
matchup("saving-beats-full-buy-headline", "How often a saving side beats a full buy",
        "Share of rounds won by a side with almost no main weapons against a side that bought fully. " + BUY_NOTE, "Saving (pistols only)", "Full buy", "Saving side beats a full buy", "#d1495b")
matchup("partial-beats-full-buy-headline", "How often a partial buy beats a full buy",
        "Share of rounds won by a side where only two or three players have a main weapon, against a side that bought fully. " + BUY_NOTE, "Partial buy", "Full buy", "Partial buy beats a full buy", "#edae49")
chart("full-buy-share-headline", "Win rate on a full buy",
      "Share of rounds a side wins when it buys fully, whatever the other side bought. " + BUY_NOTE,
      "fct_round_sides", [], [RS + "win_rate"], headline(RS + "win_rate", "Win rate on a full buy", color="#2e8b57"), D2, rules=[(RS + "buy_type", "equals", ["Full buy"])])
chart("win-rate-by-buy-type", "Win rate by what a side bought",
      "Share of rounds won by each side for each kind of buy. " + BUY_NOTE,
      "fct_round_sides", [RS + "buy_type", RS + "side_label"], [RS + "win_rate"],
      cart(RS + "buy_type", RS + "win_rate", RS + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES, xAxisType="category",
           xCustomOrder=BUY_ORDER, xName="", yName="Share of rounds won", m1Name="Win rate", yRange="includeZero", barBorderRadius=4),
      D2)
chart("rounds-by-buy-type", "How often each side makes each kind of buy",
      "Rounds counted by what each side bought. " + BUY_NOTE,
      "fct_round_sides", [RS + "buy_type", RS + "side_label"], [RS + "side_rounds"],
      cart(RS + "buy_type", RS + "side_rounds", RS + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES, xAxisType="category",
           xCustomOrder=BUY_ORDER, xName="", yName="Rounds", m1Name="Rounds", barBorderRadius=4),
      D2)
chart("win-rate-against-a-full-buy", "Win rate against a side that bought fully",
      "Share of rounds a side wins when the other side has a full buy, by what it bought itself. Two full buys meet on even terms; a saving side wins about one round in eight. " + BUY_NOTE,
      "fct_round_sides", [RS + "buy_type", RS + "side_label"], [RS + "win_rate"],
      cart(RS + "buy_type", RS + "win_rate", RS + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES, xAxisType="category",
           xCustomOrder="Saving (pistols only),Partial buy,Full buy", xName="This side's buy", yName="Share of rounds won against a full buy", m1Name="Win rate", yRange="includeZero", barBorderRadius=4),
      D2, rules=[(RS + "opponent_buy_type", "equals", ["Full buy"]), (RS + "buy_type", "notEquals", ["Pistol round"])])
chart("money-left-by-round", "Money left after buying, by round",
      "Average money a side's five players have left between them once buy time ends, for each round of regulation play. Money builds up through each half and resets when teams swap sides after round 12.",
      "fct_round_sides", [RS + "round_number", RS + "side_label"], [RS + "average_money_left"],
      cart(RS + "round_number", RS + "average_money_left", RS + "side_label", seriesType="line", lineWidth=2.5, showSymbols=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES,
           xAxisType="category", xName="Round", yName="Money left between five players ($)", m1Name="Money left", markLineType="custom", markLineValue="12.5", markLineLabel="none"),
      D2, rules=[(RS + "is_overtime", "equals", [False]), (RS + "round_number", "lessThanOrEqual", [24])], sorts=[(RS + "round_number", False)], limit=200)
chart("buy-after-winning-or-losing", "What a team buys after winning or losing the round before",
      "The share of rounds in which a team makes each kind of buy, split by whether it won or lost the round before. A team that has just won almost always has the weapons for a full buy; a team that has just lost saves or part-buys about four times in ten. Pistol rounds are left out.",
      "fct_round_sides", [RS + "previous_round_result", RS + "buy_type"], [RS + "side_rounds"],
      cart(RS + "previous_round_result", RS + "side_rounds", RS + "buy_type", seriesType="bar", stack="percent", showLegend=True, legendPosition="top", splitColorGroups=BUYS, xAxisType="category",
           xName="", yName="Share of rounds", m1Name="Rounds", tooltipStackPercent=True),
      D2, rules=[(RS + "previous_round_result", "notNull", []), (RS + "buy_type", "notEquals", ["Pistol round"])])
chart("win-rate-after-winning-or-losing", "Win rate after winning or losing the round before",
      "Share of rounds a team wins, split by whether it won or lost the round before. Winning teams keep better weapons and more money, so wins tend to follow wins.",
      "fct_round_sides", [RS + "previous_round_result", RS + "side_label"], [RS + "win_rate"],
      cart(RS + "previous_round_result", RS + "win_rate", RS + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES, xAxisType="category",
           xName="", yName="Share of rounds won", m1Name="Win rate", yRange="includeZero", barBorderRadius=4),
      D2, rules=[(RS + "previous_round_result", "notNull", [])])

# ---------- Dashboard 3: weapons and utility ----------
chart("kills-headline", "Kills in the dataset", "Every time a player killed an opponent. Deaths from the bomb, falls and team-mates are not counted.",
      "fct_kills", [], [K + "kills"], headline(K + "kills", "Kills", style="compact"), D3)
chart("headshot-rate-headline", "Share of kills that are headshots", "Share of kills where the killing shot hit the head, which does about four times the damage of a body shot.",
      "fct_kills", [], [K + "headshot_rate"], headline(K + "headshot_rate", "Kills by headshot", color="#d1495b"), D3)
chart("through-smoke-headline", "Share of kills made through smoke", "Share of kills where the shot passed through a smoke grenade's cloud, so the killer could not see the victim.",
      "fct_kills", [], [K + "through_smoke_rate"], headline(K + "through_smoke_rate", "Kills through smoke", color="#6a4ce2"), D3)
chart("kills-by-weapon", "The weapons that get the kills",
      "Kills by weapon, for the 15 most used. The AK-47 can only be bought by attackers and the M4A4 and M4A1-S only by defenders. The AWP is the sniper rifle that kills with one body shot.",
      "fct_kills", [K + "weapon_name"], [K + "kills"],
      cart(K + "weapon_name", K + "kills", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=INK, m1Name="Kills", xAxisType="category", xName="", yName="Kills", barBorderRadius=4),
      D3, sorts=[(K + "kills", True)], limit=15)
MAIN_TYPES = ["Pistol", "SMG", "Rifle", "Sniper rifle", "Shotgun"]
chart("headshot-rate-by-weapon-type", "Headshot rate by kind of weapon",
      "Share of kills that are headshots for each kind of weapon. Sniper rifles kill with a body shot, so their users rarely need the head.",
      "fct_kills", [K + "weapon_type"], [K + "headshot_rate"],
      cart(K + "weapon_type", K + "headshot_rate", seriesType="bar", showDataLabels=True, showLegend=False, m1Color="#d1495b", m1Name="Headshot rate", xAxisType="category", xName="", yName="Share of kills by headshot", yRange="includeZero", barBorderRadius=4),
      D3, rules=[(K + "weapon_type", "equals", MAIN_TYPES)], sorts=[(K + "headshot_rate", True)])
chart("kill-distance-by-weapon-type", "Typical kill distance by kind of weapon",
      "The middle distance between killer and victim for each kind of weapon, in metres: half of kills are closer, half further.",
      "fct_kills", [K + "weapon_type"], [K + "median_distance_metres"],
      cart(K + "weapon_type", K + "median_distance_metres", seriesType="bar", showDataLabels=True, showLegend=False, m1Color="#6a4ce2", m1Name="Typical distance", xAxisType="category", xName="", yName="Metres", yRange="includeZero", barBorderRadius=4),
      D3, rules=[(K + "weapon_type", "equals", MAIN_TYPES)], sorts=[(K + "median_distance_metres", True)])
# ---------- Weapon prices and rewards (joined in the semantic layer) ----------
W, KT = "dim_weapon_stats_", "killer_team_"
WEAPON_FILE = (" Prices and kill rewards come from Counter-Strike 2's own weapon file and are today's figures, joined to the kills in the semantic layer on the weapon.")
KINDS = ("Pistol=pistol=#9aa0a6; SMG=smg=#edae49; Rifle=rifle=#2e8b57; Sniper rifle=sniper=#6a4ce2; Shotgun=shotgun=#8fb8e8; "
         "Grenade=grenade=#d1495b; Knife=knife=#2b2d42; Other=other=#c9d6e8; Equipment=equipment=#f0cf8e")
chart("kill-money-headline", "Money earned from kills",
      "Money paid to killers' teams for every kill in the dataset. A kill pays the killer the weapon's kill reward, from $100 for an AWP to $1,500 for a knife." + WEAPON_FILE,
      "fct_kills", [], [K + "kill_reward_money"], headline(K + "kill_reward_money", "Money earned from kills", color="#2e8b57", style="compact"), D3)
chart("kill-money-by-weapon", "What the kills paid, by weapon",
      "Money earned from kills with each weapon, for the 12 that earned the most. Most weapons pay $300 a kill, SMGs pay $600 and the AWP only $100, to stop the strongest weapon also paying the most. "
      "So the AWP, with the second most kills of any weapon (4,376), earned less than the MP9 did from 1,253 kills." + WEAPON_FILE,
      "fct_kills", [K + "weapon_name"], [K + "kill_reward_money"],
      cart(K + "weapon_name", K + "kill_reward_money", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color="#2e8b57", m1Name="Money earned from kills",
           xAxisType="category", xName="", yName="Money earned from kills ($)", barBorderRadius=4),
      D3, rules=[(K + "weapon_name", "notEquals", ["Other (such as fire)"])], sorts=[(K + "kill_reward_money", True)], limit=12)
chart("kills-by-buy-type", "What each kind of buy kills with",
      "Share of a team's kills made with each kind of weapon, by what the team bought that round. A team on a full buy makes four kills in five with rifles. "
      "A saving team buys at most one main weapon, yet still makes about a quarter of its kills with rifles, sniper rifles and SMGs, from that one player or from weapons picked up during the round. "
      "Each kill is joined in the semantic layer to the killer's team's buy that round. " + BUY_NOTE,
      "fct_kills", [KT + "buy_type", K + "weapon_type"], [K + "kills"],
      cart(KT + "buy_type", K + "kills", K + "weapon_type", seriesType="bar", stack="percent", showLegend=True, legendPosition="top", splitColorGroups=KINDS, xAxisType="category",
           xCustomOrder=BUY_ORDER, xName="Killer's team bought", yName="Share of the team's kills", m1Name="Kills", tooltipStackPercent=True),
      D3, limit=200)
chart("weapon-prices-and-kills", "Weapon prices, kill rewards and kills",
      "For the 20 weapons with the most kills: what each costs, what each kill with it pays, how much one bullet does to an unarmoured body (a player has 100 health), the share of damage that gets through armour, "
      "and its kills, headshot rate and the money its kills earned." + WEAPON_FILE,
      "fct_kills", [K + "weapon_name", W + "price_usd", W + "kill_award_usd", W + "damage", W + "armour_penetration"], [K + "kills", K + "headshot_rate", K + "kill_reward_money"],
      table({K + "weapon_name": "Weapon", W + "price_usd": "Price", W + "kill_award_usd": "Kill reward", W + "damage": "Damage per bullet", W + "armour_penetration": "Gets through armour",
             K + "kills": "Kills", K + "headshot_rate": "Headshot rate", K + "kill_reward_money": "Money earned from kills"}),
      D3, rules=[(K + "weapon_name", "notEquals", ["Other (such as fire)"])], sorts=[(K + "kills", True)], limit=20)

GRENADES = "Smoke=smoke=#9aa0a6; Flashbang=flash=#edae49; Fire=fire=#d1495b; HE grenade=he=#2e8b57; Decoy=decoy=#6a4ce2"
chart("grenades-per-round", "Grenades thrown per round, by side",
      "Smokes block sight, flashbangs blind, fire grenades burn an area and HE grenades explode. Counted per round in which the side threw at least one of that kind.",
      "fct_grenades", [G + "grenade_type", G + "side_label"], [G + "grenades_per_round"],
      cart(G + "grenade_type", G + "grenades_per_round", G + "side_label", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SIDES, xAxisType="category",
           xName="", yName="Grenades per round", m1Name="Grenades per round", yRange="includeZero", barBorderRadius=4),
      D3, rules=[(G + "grenade_type", "notEquals", ["Decoy", "Other"])], sorts=[(G + "grenades_per_round", True)])
chart("when-grenades-are-thrown", "When in the round grenades are thrown",
      "Grenades thrown in each ten seconds of the round (20 means 20 to 29 seconds after players can move). More than half are thrown in the first 20 seconds, as both sides fight for position, and fewer in every ten seconds after that.",
      "fct_grenades", [G + "ten_second_band", G + "grenade_type"], [G + "grenades_thrown"],
      cart(G + "ten_second_band", G + "grenades_thrown", G + "grenade_type", seriesType="bar", stack="normal", showLegend=True, legendPosition="top", splitColorGroups=GRENADES, xAxisType="category",
           xName="Seconds into the round (ten-second bands)", yName="Grenades thrown", m1Name="Grenades"),
      D3, rules=[(G + "ten_second_band", "lessThanOrEqual", [110]), (G + "grenade_type", "notEquals", ["Decoy", "Other"])], sorts=[(G + "ten_second_band", False)], limit=500)
SITES = "A=a=#6a4ce2; B=b=#2e8b57"
chart("bomb-site-choice", "Which bomb site attackers choose, by map",
      "Each map has two places the bomb can be planted, A and B. The share of plants at each shows which site attackers prefer.",
      "fct_rounds", [R + "map_name", R + "bomb_site"], [R + "rounds"],
      cart(R + "map_name", R + "rounds", R + "bomb_site", seriesType="bar", stack="percent", showLegend=True, legendPosition="top", splitColorGroups=SITES, xAxisType="category",
           xName="", yName="Share of bomb plants", m1Name="Plants", tooltipStackPercent=True),
      D3, rules=[(R + "bomb_planted", "equals", [True])], sorts=[(R + "map_name", False)])
chart("win-rate-after-planting", "How often attackers win once the bomb is planted",
      "Share of rounds the attackers win after planting the bomb at each site. Once the bomb is down the defenders have 40 seconds to retake the site and defuse it.",
      "fct_rounds", [R + "map_name", R + "bomb_site"], [R + "t_win_rate"],
      cart(R + "map_name", R + "t_win_rate", R + "bomb_site", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", splitColorGroups=SITES, xAxisType="category",
           xName="", yName="Attackers' win rate after planting", m1Name="Win rate", yRange="includeZero", barBorderRadius=4),
      D3, rules=[(R + "bomb_planted", "equals", [True])], sorts=[(R + "map_name", False)])

# ---------- Dashboard 5: named teams and the older game (Valve's standings and ESTA) ----------
TS, TM, TW, TD = "fct_team_standings_", "fct_team_matches_", "fct_team_winnings_", "dim_teams_"
CR, CK, DM, DB = "fct_csgo_round_sides_", "fct_csgo_kills_", "dim_maps_", "dim_buy_types_"
D5 = "teams-and-the-older-game"
VALVE = (" Source: Counter-Strike regional standings by Valve (github.com/ValveSoftware/counter-strike_regional_standings), event data provided by HLTV.org. "
         "Valve states no licence; included at Lightdash's discretion.")
ESTA = (" Source: ESTA (Esports Trajectories and Actions) by Peter Xenopoulos and contributors, CC BY-SA 4.0; this chart is shared under the same licence. "
        "CS2 figures: CounterStrike-1K by Anirudhh Ramesh, CC BY-NC 4.0.")
GAMES = "Counter-Strike 2 (2025)=cs2=" + CT_COLOUR + "; CS:GO (2021 to 2022)=csgo=" + T_COLOUR
GAP_ORDER = "Under 50 points,50 to 99 points,100 to 199 points,200 to 399 points,400 points or more"
FAV = [(TM + "is_favourite", "equals", [True])]
chart("favourite-win-rate-headline", "How often the higher-ranked team wins",
      "Share of matches between two ranked teams won by the one with more points in Valve's standings the month before. Covers matches from February 2024 to November 2026." + VALVE,
      "fct_team_matches", [], [TM + "match_win_rate"], headline(TM + "match_win_rate", "Won by the higher-ranked team", color="#2e8b57"), D5, rules=FAV)
chart("big-gap-win-rate-headline", "How often a team 400 or more points ahead wins",
      "Share of matches won by the higher-ranked team when it was at least 400 points ahead in Valve's standings, about the gap between a top-10 team and one ranked 60th." + VALVE,
      "fct_team_matches", [], [TM + "match_win_rate"], headline(TM + "match_win_rate", "Won when 400+ points ahead", color="#2e8b57"), D5,
      rules=FAV + [(TM + "points_gap_band", "equals", ["400 points or more"])])
chart("ranked-matches-headline", "Matches between two ranked teams",
      "Matches since February 2024 where both teams were in Valve's standings the month before, each counted once." + VALVE,
      "fct_team_matches", [], [TM + "ranked_matches"], headline(TM + "ranked_matches", "Matches between ranked teams"), D5, rules=FAV)
chart("favourite-win-rate-by-gap", "How often the higher-ranked team wins, by the gap in points",
      "Share of matches won by the team with more points in Valve's standings the month before, by how far ahead it was. A close gap is little better than a coin toss; a big one wins about four times in five. "
      "Valve's own test of its model, in the same repository, finds the same pattern." + VALVE,
      "fct_team_matches", [TM + "points_gap_band"], [TM + "match_win_rate", TM + "ranked_matches"],
      cart(TM + "points_gap_band", TM + "match_win_rate", seriesType="bar", showDataLabels=True, showLegend=False, m1Color="#2e8b57", m1Name="Higher-ranked team's win rate",
           xAxisType="category", xCustomOrder=GAP_ORDER, xName="How far ahead the higher-ranked team was", yName="Matches won", yRange="includeZero", barBorderRadius=4,
           markLineType="value", markLineValue=0.5, markLineLabel="Coin toss"),
      D5, rules=FAV, sorts=[(TM + "points_gap_band", False)])
chart("top-teams-points-over-time", "Ranking points of today's top ten teams since 2024",
      "Valve's ranking points for each team in the latest top ten, at every standings update since August 2024 (each team's best-ranked line-up). Points come from prize money, the strength of the teams beaten and LAN wins, adjusted for head-to-head results." + VALVE,
      "fct_team_standings", [TS + "snapshot_date", TD + "team_name"], [TS + "max_points"],
      cart(TS + "snapshot_date", TS + "max_points", TD + "team_name", seriesType="line", showLegend=True, legendPosition="top", xAxisType="time", xName="", yName="Ranking points",
           showSymbols=False, lineWidth=2),
      D5, rules=[(TD + "is_latest_top_10", "equals", [True]), (TS + "is_top_roster", "equals", [True])], sorts=[(TS + "snapshot_date", False)], limit=1000)
chart("top-20-teams", "The top 20 teams: points, prize money and line-up changes",
      "Valve's latest global standings, with each team's prize money from its ten best events of the last six months (Valve lists only those, so it is a floor) and how many times its line-up changed between monthly updates since August 2024." + VALVE,
      "dim_teams", [TD + "latest_standing", TD + "team_name", TD + "latest_region", TD + "latest_points", TD + "best_standing"], [TW + "total_prize_usd", TS + "roster_changes"],
      table({TD + "latest_standing": "Standing", TD + "team_name": "Team", TD + "latest_region": "Region", TD + "latest_points": "Points", TD + "best_standing": "Best standing since 2024",
             TW + "total_prize_usd": "Prize money, last six months", TS + "roster_changes": "Line-up changes since 2024"}),
      D5, rules=[(TD + "latest_standing", "lessThanOrEqual", [20]), (TW + "is_latest_snapshot", "equals", [True])], sorts=[(TD + "latest_standing", False)], limit=20)
chart("defenders-win-rate-both-games", "Defenders' win rate by map, CS:GO then and Counter-Strike 2 now",
      "Share of rounds won by the defending side (CT) on each map played in both datasets: professional CS:GO in 2021 and 2022 (ESTA, 1,558 matches with team names) and professional Counter-Strike 2 (CounterStrike-1K, 318 anonymous matches). "
      "Mirage has swung towards the defenders (54% to 59%) and Ancient away from them (57% to 53%). The two are joined in the semantic layer on the map." + ESTA,
      "dim_maps", [DM + "map_name"], ["fct_csgo_round_sides_csgo_defenders_win_rate", "fct_rounds_ct_win_rate"],
      cart(DM + "map_name", ["fct_csgo_round_sides_csgo_defenders_win_rate", "fct_rounds_ct_win_rate"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top",
           m1Name="CS:GO (2021 to 2022)", m2Name="Counter-Strike 2", m1Color=T_COLOUR, m2Color=CT_COLOUR, xAxisType="category", xName="", yName="Rounds won by defenders",
           yRange="includeZero", barBorderRadius=4, markLineType="value", markLineValue=0.5, markLineLabel="Even"),
      D5, rules=[(DM + "is_in_both_games", "equals", [True])], sorts=[(DM + "map_name", False)])
chart("win-rate-by-buy-both-games", "Win rate by what a side bought, CS:GO then and Counter-Strike 2 now",
      "Share of rounds won by a side, by what it bought, in professional CS:GO in 2021 and 2022 (ESTA) and professional Counter-Strike 2 (CounterStrike-1K). Buy type uses the same rule in both: how many of the side's players hold a main weapon as buy time ends. "
      "The economy works much as it did: a full buy wins 58% of rounds in both games, but a saving side now wins 13% against 15% before and a partial buy 30% against 36%. "
      "Joined in the semantic layer on the buy type. " + BUY_NOTE + ESTA,
      "dim_buy_types", [DB + "buy_type"], ["fct_csgo_round_sides_csgo_win_rate", "fct_round_sides_win_rate"],
      cart(DB + "buy_type", ["fct_csgo_round_sides_csgo_win_rate", "fct_round_sides_win_rate"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top",
           m1Name="CS:GO (2021 to 2022)", m2Name="Counter-Strike 2", m1Color=T_COLOUR, m2Color=CT_COLOUR, xAxisType="category", xCustomOrder=BUY_ORDER, xName="What the side bought",
           yName="Rounds won", yRange="includeZero", barBorderRadius=4),
      D5)
chart("headshot-rate-both-games", "Headshot rate by weapon, CS:GO then and Counter-Strike 2 now",
      "Share of kills that were headshots, for the most-used guns, in professional CS:GO in 2021 and 2022 (ESTA) and professional Counter-Strike 2 (CounterStrike-1K). Headshots are up with almost every gun: the AK-47 from 53% to 59%, the Desert Eagle from 64% to 77% and the MP9 from 46% to 61%. The AWP stays at about one in ten, as it kills with a body shot. "
      "Joined in the semantic layer on the weapon." + ESTA,
      "dim_weapon_stats", [W + "weapon_name"], ["fct_csgo_kills_csgo_headshot_rate", "fct_kills_headshot_rate", "fct_csgo_kills_csgo_kills"],
      cart(W + "weapon_name", ["fct_csgo_kills_csgo_headshot_rate", "fct_kills_headshot_rate"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top",
           m1Name="CS:GO (2021 to 2022)", m2Name="Counter-Strike 2", m1Color=T_COLOUR, m2Color=CT_COLOUR, xAxisType="category", xName="", yName="Kills by headshot",
           yRange="includeZero", barBorderRadius=4),
      D5, sorts=[("fct_csgo_kills_csgo_kills", True)], limit=8)

# ---------- Dashboard 4: about the data ----------
DS = "data_sources_"
chart("data-sources-and-loads", "Tables loaded and when", "Each table loaded from the dataset, how many rows it holds and when it was last loaded.",
      "data_sources", [DS + "table_name", DS + "source_name", DS + "licence", DS + "edition", DS + "row_count", DS + "last_loaded_at_day"], [],
      table({DS + "table_name": "Table", DS + "source_name": "Source", DS + "licence": "Licence", DS + "edition": "Edition loaded", DS + "row_count": "Rows", DS + "last_loaded_at_day": "Last loaded"}),
      D4, sorts=[(DS + "table_name", False)])

# ---------- Space ----------
(OUT / "spaces" / f"{SPACE}.space.yml").write_text(yaml.safe_dump({
    "access": {"groups": [], "inheritParentPermissions": True, "projectMemberAccessRole": None, "users": []},
    "contentType": "space", "slug": SPACE, "spaceName": "Esports", "version": 1}))


# ---------- Dashboards ----------
class Dash:
    def __init__(self): self.tiles, self.y = [], 0
    def md(self, title, content, h): self.tiles.append({"h": h, "properties": {"content": content, "hideFrame": False, "title": title}, "tabSlug": None, "type": "markdown", "w": 36, "x": 0, "y": self.y}); self.y += h
    def heading(self, text): self.tiles.append({"h": 1, "properties": {"showDivider": False, "text": text}, "tabSlug": None, "type": "heading", "w": 36, "x": 0, "y": self.y}); self.y += 1
    def row(self, h, *charts):
        x = 0
        for slug, title, w in charts:
            name = yaml.safe_load((OUT / "charts" / f"{slug}.yml").read_text())["name"]
            self.tiles.append({"h": h, "properties": {"chartName": name, "chartSlug": slug, "hideTitle": False, "title": title}, "tabSlug": None, "tileSlug": slug, "type": "saved_chart", "w": w, "x": x, "y": self.y}); x += w
        self.y += h
    def save(self, slug, name, desc, fixed=(), verified=False):
        """Every dashboard has one filter, the map. `fixed` lists tiles that keep their own map."""
        targets = {}
        for tile in self.tiles:
            if tile["type"] != "saved_chart": continue
            s = tile["tileSlug"]; t = TABLES[s]
            targets[s] = False if (s in fixed or t == "data_sources") else {"fieldId": f"{t}_map_name", "tableName": t}
        first = next((v for v in targets.values() if v), None)
        filters = [] if not targets or all(v is False for v in targets.values()) else [
            {"label": "Map", "operator": "equals", "target": first, "tileTargets": targets, "values": [], "disabled": False}]
        doc = {"config": {"isAddFilterDisabled": False, "isDateZoomDisabled": True}, "contentType": "dashboard", "description": desc,
               "filters": {"dimensions": filters, "metrics": [], "tableCalculations": []}, "name": name, "slug": slug, "spaceSlug": SPACE,
               "tabs": [], "tiles": self.tiles, "verification": None, "version": 1}
        if verified: doc["verified"] = True  # the story dashboards; every upload re-applies the badge
        (OUT / "dashboards" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


LINKS = "[How rounds are won](../how-rounds-are-won/view) · [Economy and buys](../economy-and-buys/view) · [Weapons and utility](../weapons-and-utility/view) · [Teams and the older game](../teams-and-the-older-game/view) · [About the data](../about-the-data/view)"
INTRO = ("Counter-Strike is played five against five. In each round the attackers (T) try to plant a bomb at one of two sites and the defenders (CT) try to stop them; "
         "a round is also won by wiping out the other side. The first team to 13 rounds wins, and teams swap sides after 12. ")
d = Dash()
d.md("How Counter-Strike rounds are won", INTRO + "This page looks at 6,508 rounds from 318 professional matches: which side wins, how rounds end and what the first kill is worth. "
     "The matches are anonymous, so there are no team or player names.\n\n**Choose a map at the top** to see one map on its own.\n\n" + LINKS, 4)
d.row(5, ("rounds-headline", "Rounds in the dataset", 9), ("defenders-win-rate-headline", "Rounds won by the defenders", 9),
      ("first-kill-win-rate-headline", "Rounds won by the side with the first kill", 9), ("round-length-headline", "Average round length", 9))
d.heading("Which side wins?")
d.row(9, ("win-rate-by-side-and-map", "Which side each map favours", 36))
d.heading("How do rounds end?")
d.row(8, ("how-rounds-end", "How rounds end", 18), ("round-length-by-ending", "How long rounds last, by how they end", 18))
d.heading("What is the first kill worth?")
d.row(8, ("win-rate-with-first-kill", "How much the first kill is worth, by side", 18), ("players-left-for-the-winners", "How many players the winning side has left", 18))
d.heading("Where do the fights happen?")
d.row(13, ("where-kills-happen-on-mirage", "Where kills are made on Mirage, seen from above", 20), ("where-players-die-on-mirage", "The most dangerous places on Mirage", 16))
d.save(D1, "How rounds are won", "Which side wins Counter-Strike rounds, how rounds end, what the first kill is worth and where the fights happen, across 318 professional matches.",
       fixed=("where-kills-happen-on-mirage", "where-players-die-on-mirage"), verified=True)

d = Dash()
d.md("Money decides what a team can do", INTRO + "Players earn money each round, more for winning than losing, and spend it on weapons and grenades before the round starts. "
     "A team that cannot afford rifles often saves: it buys almost nothing, expects to lose and keeps its money for a full buy later. This page shows how much that choice matters.\n\n"
     "**Choose a map at the top** to see one map on its own.\n\n" + LINKS, 4)
d.row(5, ("full-buy-share-headline", "Win rate on a full buy", 12), ("partial-beats-full-buy-headline", "A partial buy beats a full buy", 12), ("saving-beats-full-buy-headline", "A saving side beats a full buy", 12))
d.heading("Does buying more win more?")
d.row(9, ("win-rate-by-buy-type", "Win rate by what a side bought", 18), ("rounds-by-buy-type", "How often each side makes each kind of buy", 18))
d.row(9, ("win-rate-against-a-full-buy", "Win rate against a side that bought fully", 36))
d.heading("How does money move through a match?")
d.row(9, ("money-left-by-round", "Money left after buying, by round", 36))
d.heading("What does losing a round do to the next one?")
d.row(9, ("buy-after-winning-or-losing", "What a team buys after winning or losing", 18), ("win-rate-after-winning-or-losing", "Win rate after winning or losing", 18))
d.save(D2, "Economy and buys", "How the money a Counter-Strike team has, and what it buys, changes its chance of winning the round.", verified=True)

d = Dash()
d.md("What players fight with", INTRO + "This page covers the weapons that get the kills and the grenades thrown around them. "
     "Players call grenades utility: smokes to block sight, flashbangs to blind, fire to hold an area. "
     "Each weapon's price and kill reward come from the game's own weapon file, joined to the kills in the semantic layer.\n\n**Choose a map at the top** to see one map on its own.\n\n" + LINKS, 4)
d.row(5, ("kills-headline", "Kills in the dataset", 12), ("headshot-rate-headline", "Kills by headshot", 12), ("through-smoke-headline", "Kills through smoke", 12))
d.heading("Which weapons get the kills?")
d.row(11, ("kills-by-weapon", "The weapons that get the kills", 16), ("headshot-rate-by-weapon-type", "Headshot rate by kind of weapon", 10), ("kill-distance-by-weapon-type", "Typical kill distance by kind of weapon", 10))
d.heading("What does a kill pay?")
d.row(9, ("kill-money-headline", "Money earned from kills", 8), ("kill-money-by-weapon", "What the kills paid, by weapon", 14), ("kills-by-buy-type", "What each kind of buy kills with", 14))
d.row(10, ("weapon-prices-and-kills", "Weapon prices, kill rewards and kills", 36))
d.heading("How are grenades used?")
d.row(9, ("grenades-per-round", "Grenades thrown per round, by side", 16), ("when-grenades-are-thrown", "When in the round grenades are thrown", 20))
d.heading("Where does the bomb go down?")
d.row(9, ("bomb-site-choice", "Which bomb site attackers choose, by map", 18), ("win-rate-after-planting", "How often attackers win once the bomb is planted", 18))
d.save(D3, "Weapons and utility", "The weapons that get the kills, how grenades are used and where the bomb is planted, across 318 professional Counter-Strike matches.", verified=True)

d = Dash()
d.md("Named teams, and the game before", "The rest of this project is anonymous Counter-Strike 2 matches: no teams, players or dates. This page adds two sources that do name them.\n\n"
     "- **Valve's regional standings.** Valve ranks every professional roster about once a month to decide who is invited to its Major tournaments, and publishes the rankings, the matches behind them and each roster's prize money. "
     "That shows how well the ranking predicts who wins.\n"
     "- **ESTA**, 1,558 professional matches of the older game, CS:GO, from 2021 and 2022, with team names. Joined to the Counter-Strike 2 data on the map, the buy and the weapon, it shows what changed between the two games. "
     "CS:GO matches were first to 16 rounds, not 13.\n\n"
     "Neither has a plain open licence: Valve states none, and ESTA is CC BY-SA 4.0, so charts built from ESTA are shared under the same licence. Both are included at Lightdash's discretion.\n\n" + LINKS, 5)
d.row(5, ("favourite-win-rate-headline", "Won by the higher-ranked team", 12), ("big-gap-win-rate-headline", "Won when 400+ points ahead", 12), ("ranked-matches-headline", "Matches between ranked teams", 12))
d.heading("Does Valve's ranking predict who wins?")
d.row(9, ("favourite-win-rate-by-gap", "How often the higher-ranked team wins, by the gap in points", 36))
d.heading("Who is on top?")
d.row(10, ("top-teams-points-over-time", "Ranking points of today's top ten teams since 2024", 20), ("top-20-teams", "The top 20 teams", 16))
d.heading("What changed between CS:GO and Counter-Strike 2?")
d.row(9, ("defenders-win-rate-both-games", "Defenders' win rate by map, then and now", 18), ("win-rate-by-buy-both-games", "Win rate by what a side bought, then and now", 18))
d.row(9, ("headshot-rate-both-games", "Headshot rate by weapon, then and now", 36))
d.save(D5, "Teams and the older game", "Valve's team rankings and the matches behind them, and professional CS:GO from 2021 and 2022 set against Counter-Strike 2 on the map, the buy and the weapon.",
       fixed=("favourite-win-rate-headline", "big-gap-win-rate-headline", "ranked-matches-headline", "favourite-win-rate-by-gap", "top-teams-points-over-time", "top-20-teams",
              "defenders-win-rate-both-games", "win-rate-by-buy-both-games", "headshot-rate-both-games"), verified=True)

d = Dash()
d.md("About this project", "Everything here comes from [CounterStrike-1K](https://arnieramesh.com/counterstrike/dataset/), a research dataset of 318 professional Counter-Strike 2 matches "
     "built by Anirudhh Ramesh for training AI models. This project uses its tables of game events and player positions, 64 readings a second.\n\n"
     "**Source: CounterStrike-1K by Anirudhh Ramesh, https://arnieramesh.com/counterstrike/dataset/. Released for non-commercial research under CC BY-NC 4.0.**\n\n"
     "Weapon prices, kill rewards and handling come from Counter-Strike 2's own weapon file (`weapons.vdata`), read from SteamDatabase's GameTracking-CS2 copy of the game files.\n\n"
     "**Counter-Strike 2, its maps, models, and game assets remain Valve's property.** Lightdash confirmed on 3 December 2026 that the project may use these figures from Valve's game files.\n\n"
     "Team rankings, matches and prize money come from [Valve's Counter-Strike regional standings](https://github.com/ValveSoftware/counter-strike_regional_standings); Valve credits HLTV.org for the event data. The repository states no licence; it is included at Lightdash's discretion (3 December 2026).\n\n"
     "Professional CS:GO matches from 2021 and 2022 come from [ESTA](https://github.com/pnxenopoulos/esta) by Peter Xenopoulos and contributors, under CC BY-SA 4.0 (included at Lightdash's discretion, 3 December 2026). ShareAlike: the tables and charts built from ESTA are shared under CC BY-SA 4.0.\n\n" + LINKS, 7)
d.md("What to know before reading the numbers", "- **The matches are anonymous.** There are no team names, player names, dates or tournaments. Players are numbered 1 to 10 within a match, and Player 3 in one match is not Player 3 in another.\n"
     "- **Some rounds are missing.** The dataset keeps a round only when all ten players' recordings passed its checks, so a match can have gaps.\n"
     "- **Round times start when players can move.** Seconds into a round are counted from the end of buy time, the 20 seconds or so players get to buy weapons.\n"
     "- **Left out:** the dataset's video, audio, body poses and camera data, which make up nearly all of its 19 TB.\n"
     "- **Map images in the round replay** and its 3D view come from the game's own overhead maps and map geometry, which are Valve's property.\n"
     "- **Weapon prices are today's.** The weapon file is read as the game is now, so a weapon whose price or kill reward changed in an update after a match was played shows today's figure.\n"
     "- **Tables are joined in Lightdash.** Kills join the killer's team's buy that round and the weapon's price; player rounds join the team's buy. Lightdash keeps totals right across the joins.\n"
     "- **Buy types are ours.** The dataset does not label buys. A side's buy is worked out from how many of its players hold a rifle, sniper rifle, SMG, shotgun or machine gun as the round starts.", 7)
d.row(7, ("data-sources-and-loads", "Tables loaded and when", 36))
d.save(D4, "About the data", "Where the data comes from, its licence, what was left out and when it was last loaded.")
print(len(list((OUT / "charts").glob("*.yml"))), "charts")
