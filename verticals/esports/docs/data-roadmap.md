# Data roadmap: what else could join the esports showcase

Written 2026-12-03. Covers what the project holds today, open data that could join it, and a verdict on each: added, recommended next, or needs a decision.

## What is here today

One source: CounterStrike-1K (CC BY-NC 4.0), 318 professional Counter-Strike 2 matches and 6,508 rounds across 8 maps, with every event and each player's state 64 times a second. The matches are anonymous: no team names, player names, dates or tournaments. The dataset's `hltv_url` column is empty for every match, so nothing ties a match to a real event.

That anonymity decides what can join. Anything keyed on a team, a player, an event or a date has nothing to join to. What can join is anything keyed on the things the dataset does name: the **map**, the **weapon**, the **map area** (callout names such as "A Site") and the **round number**.

Before this change nothing was joined in the semantic layer; every explore was a single table.

## Added in this change

### Semantic-layer joins between the existing tables

Every table now has a primary key, and these joins exist in Lightdash (all many-to-one, so Lightdash keeps totals right):

| Explore | Joins | What it lets you ask |
|---|---|---|
| Kills | the killer's team that round (Round sides), the weapon's price and handling, the match | What a team on a saving round kills with; how much money kills earn |
| Player rounds | the player's team that round (Round sides), the match | How a player does when the team saved against a full buy |
| Rounds, Round sides | the match | Any round figure by match |

### Counter-Strike 2 weapon settings

| | |
|---|---|
| Source | Counter-Strike 2's `scripts/weapons.vdata`, read from SteamDatabase's GameTracking-CS2 copy of the game files |
| Licence | Facts (prices, rewards, damage) read from Valve's game files. The files remain Valve's property. Same footing as the overhead map images the replay app already uses |
| Cadence | Changes with game updates; loaded by hand with `make load SOURCE=cs2_weapon_stats` |
| Join key | Weapon name (`dim_weapon_stats`, joined to Kills) |
| Story | What a kill pays. Most kills pay $300, SMG kills $600, shotguns up to $900, a knife $1,500 and the AWP only $100, so the economy rewards cheap weapons. New charts on the Weapons and utility dashboard |

Caveat: the figures are today's game's. A weapon whose price changed in an update after a match was played shows today's price.

## Added on 2026-12-03

The rule for sources without a plain open licence: get as much as possible, prefer an open source where one covers the same thing, and record the decision with the terms.

| Source | Terms | Decision | Joins | Story |
|---|---|---|---|---|
| **Valve's regional standings** (rankings since August 2024, the matches behind them, prize winnings) | No licence file; published openly by Valve, event data credited to HLTV.org | Included at Lightdash's discretion, 2026-12-03 | Team name, through the new `dim_teams` hub (the CounterStrike-1K matches stay anonymous, so not to them) | How often the higher-ranked team wins (62% overall, 79% when 400+ points ahead); today's top ten over time; prize money and line-up changes |
| **ESTA** (1,558 CS:GO matches, 2021 to 2022, named teams) | CC BY-SA 4.0 | Included at Lightdash's discretion, 2026-12-03; ShareAlike recorded in `NOTICE.md` and on each chart | Map (`dim_maps`), buy type (`dim_buy_types`), weapon (`dim_weapon_stats`) to the Counter-Strike 2 data; team name to `dim_teams` | What changed from CS:GO to Counter-Strike 2: each side's win rate by map, win rate by buy, headshot rate by weapon |
| **Valve's game-file weapon figures** (already in use) | Valve's property | Confirmed by Lightdash on 2026-12-03 | Weapon | Unchanged |

## Recommended next (no licence questions)

| Candidate | Source and licence | Join key | Story |
|---|---|---|---|
| Map area sizes and sites | awpy's map data release (MIT code; the map data is Valve's, already used for the replay app's radar images and meshes) | Map and area name | Kills per square metre: which areas are the most dangerous for their size, not only in total |
| Map facts seed | Hand-written from Valve's own update notes: the year each map was added to or reworked in CS2, number of bomb sites, whether it has a mid | Map | Do older, more practised maps favour one side? Only 8 maps, so this is colour, not analysis |
| Automatic weapon reload | Add the weapon settings source to the deploy workflow so it reloads on each push when the edition changes | n/a | Keeps prices current without a hand load |

## Needs a decision

| Candidate | Why it needs a decision |
|---|---|
| **Liquipedia Counter-Strike** (map pool history, tournament results, team rosters) | CC BY-SA 3.0, ShareAlike; approved for inclusion on 2026-12-03. **Not added:** the network this was built on blocks liquipedia.net (its firewall redirects the site to a "blocked" page and resets secure connections), so nothing could be fetched on 2026-12-03. Its API terms also ask for a rate of one request every two seconds (one parse every 30 seconds) and a named User-Agent, and its LPDB data API needs an approved key. Retry from a network that allows the site, or apply for an LPDB key. Valve's standings now cover the teams, results and prize money, so what Liquipedia would add is the map pool timeline |
| **HLTV** (results, rankings, player ratings) | Its terms forbid scraping. Not recommended |
| **Kaggle "CS:GO Professional Matches"** and similar | Scraped from HLTV; licences on these uploads do not settle HLTV's terms. CS:GO, not CS2. Not recommended |
| **Steam player counts** (Steam Web API `GetNumberOfCurrentPlayers`) | Allowed under the Steam Web API terms, but needs an API key for history from third parties, and there is no date in the match data to join on. Context only |
| **Naming the matches** | The dataset's `demo_sha256` could in principle be matched to HLTV demo downloads to recover teams and events. That needs HLTV downloads (see above) and would undo the dataset's anonymity. Not recommended |
