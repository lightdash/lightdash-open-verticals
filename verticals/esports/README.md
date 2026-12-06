# Esports demo

A Lightdash demo project on how Counter-Strike rounds are won, built on [CounterStrike-1K](https://arnieramesh.com/counterstrike/dataset/): 318 professional Counter-Strike 2 matches and 6,508 rounds across 8 maps, with every shot, kill, grenade and bomb plant, and each player's position, health and money 64 times a second.

Loaders pull the dataset's tables from Hugging Face into BigQuery. dbt builds the models. Charts, dashboards and the round replay app are kept as code in `lightdash/`. "Esports" on analytics.lightdash.cloud, project `8722b7a9-f2e8-4c31-af55-20252da1f5d1`: https://analytics.lightdash.cloud/projects/8722b7a9-f2e8-4c31-af55-20252da1f5d1/home. A push to main that changes `verticals/esports/` rebuilds the models and redeploys the content and the app (see "How it runs on main").

## Data licence

The code here is MIT licensed. The data is not: see `NOTICE.md`.

- Source: CounterStrike-1K by Anirudhh Ramesh, https://arnieramesh.com/counterstrike/dataset/. Released for non-commercial research under CC BY-NC 4.0.
- Weapon prices, kill rewards and handling: Counter-Strike 2's `weapons.vdata`, read from [SteamDatabase's GameTracking-CS2](https://github.com/SteamDatabase/GameTracking-CS2) copy of the game files.
- Counter-Strike 2, its maps, models, and game assets remain Valve's property. Lightdash confirmed on 2026-12-03 that the project may use the weapon figures read from Valve's game files.
- Team rankings, matches and prize money: [Valve's Counter-Strike regional standings](https://github.com/ValveSoftware/counter-strike_regional_standings), event data provided by HLTV.org. The repository states no licence; included at Lightdash's discretion, 2026-12-03.
- Professional CS:GO matches 2021 to 2022: [ESTA](https://github.com/pnxenopoulos/esta) by Peter Xenopoulos and contributors, CC BY-SA 4.0, included at Lightdash's discretion, 2026-12-03. ShareAlike: the tables and charts built from ESTA are offered under CC BY-SA 4.0.

No dataset files or video are stored in this repo. The replay app does include the game's own overhead map images (one per map, in `lightdash/apps/round-replay/src/assets/radars`), taken from Counter-Strike 2's files as packaged by the [awpy](https://github.com/pnxenopoulos/awpy) project's data release 2000951. It also includes each map's 3D shape for the replay's 3D view (`src/assets/meshes`, about 1 MB): the game's geometry from the same release, rebuilt in small blocks by `scripts/build_map_meshes.py`. Both are Valve's property or derived from it, and are not covered by this repo's MIT licence. For a map with no image, the app falls back to an outline drawn from where players stood.

## Setup

You need `uv`, Node 24, the Google Cloud CLI and a Google Cloud project with BigQuery, named in `GCP_PROJECT`. The loaders, `scripts/build_map_meshes.py`, `profiles/profiles.yml` and the dbt sources read it; without it they use the maintainers' project, `lightdash-analytics`, which you cannot write to.

```bash
make install
make auth
```

## Commands

Run `make` to list everything. The common ones:

```bash
make test       # loader unit tests and the round replay app's tests
make load       # load the dataset, if it has changed since the last load
make load FORCE=1
make load SOURCE=counterstrike_1k_poses_thin   # one source only
make build      # dbt seed, run and test, every model
make build-light # the same without the four models that read the 500M-row states table
make deploy     # deploy the semantic layer
make upload     # upload charts and dashboards
make upload-app # upload the round replay app
```

The CounterStrike-1K and ESTA loads are run by hand, and so is the full `make build` after them: four models read the whole states table (about $0.50 a run), and they only change when the data does. The workflows run `make build-light`.

`make load` for CounterStrike-1K downloads about 8 GB a batch of matches at a time and takes around half an hour. If it stops, run it again: it carries on from the matches already loaded and only replaces the live tables once every match is in.

`make build` writes to the dev datasets. The live project reads the `ci` target, which needs the service account's key: `DBT_TARGET=ci GOOGLE_APPLICATION_CREDENTIALS=<key file> make build-light deploy`.

## What each target needs

| Target | Needs |
|---|---|
| `make install`, `make test`, `make validate` | Nothing: no credentials, no network beyond package installs. This is what a pull request runs. |
| `make load` | `GCP_PROJECT`, and Google credentials with write access to `$GCP_PROJECT.lightdash_demo_esports_raw` (and `lightdash_demo_esports_poses_raw` for the full body poses). There is no dev raw dataset: `loaders/bq.py` fixes the raw dataset, so every load writes the raw tables in that project. No source needs an API key. |
| `make build`, `make build-light`, `make parse` | Google credentials (`make auth`, or `GOOGLE_APPLICATION_CREDENTIALS` for the `ci` target). The project is `GCP_PROJECT`, and the datasets come from `profiles/profiles.yml`: the `dev` target by default, the live datasets with `DBT_TARGET=ci`. |
| `make deploy`, `make upload` | `LIGHTDASH_URL`, `LIGHTDASH_API_KEY` and `LIGHTDASH_PROJECT` (the Makefile defaults it to the Esports project, so always set your own if you are not Lightdash staff). `make upload` also pins the lead dashboards to the project home page. A Developer token on the project is enough. |
| `make upload-app` | The same three variables, with a token that is Admin on the project: uploading a data app needs Admin. |

There is no `make check`, `freshness` or `catalog` target here.

## How it runs on main

Esports keeps its own workflows instead of the shared Refresh and Admin:

- `Esports refresh` (`.github/workflows/esports-refresh.yml`, at the root of this repository): on Mondays at 10:45 UTC it loads the two sources that change (`valve_standings` and `cs2_weapon_stats`) when their edition is new, then builds the light models, deploys and uploads. A push to main that changes `verticals/esports/` does the same without loading. It runs in the `esports` GitHub Environment with esports' own Google service account and a Developer token. Lightdash staff start it by hand with `gh workflow run esports-refresh.yml -R lightdash/lightdash-open-verticals` (add `-f source=<id>` to load one source instead of the weekly two, for example `esta`; `-f force=true` to reload an unchanged edition).
- `Esports admin` (`.github/workflows/esports-admin.yml`): the custom chart types, the round replay app, data app thumbnails and homepages, after every Esports refresh on main, with the Admin token in `esports-admin`. By hand: `gh workflow run esports-admin.yml -R lightdash/lightdash-open-verticals`.

Esports has no copy on demo.lightdash.com, so neither workflow has a demo leg. Pull requests run the shared Validate workflow: `make test` and `make validate`, with no secrets.

## Where the data goes

| Dataset | Contents |
|---|---|
| `lightdash-analytics.lightdash_demo_esports_raw` | One table per source file kind, plus `_load_log` |
| `lightdash-analytics.lightdash_demo_esports`, `_stg` | Models Lightdash reads and the staging models under them (the `ci` target) |
| `lightdash-analytics.lightdash_demo_esports_dev`, `_dev_stg` | The same from a local `make build` |

| Raw table | What it holds |
|---|---|
| `cs_matches` | One row per match: map and the dataset's train, val or test split |
| `cs_rounds` | One row per round the dataset kept |
| `cs_events` | One row per game event |
| `cs_states` | One row per player per tick (64 a second): position, health, money, weapons. About 500M rows, clustered by map, match and round |
| `cs_actions` | One row per player per tick: mouse movement and buttons. Loaded but not modelled yet |
| `cs_poses_thin` | Players' body poses for three matches, thinned as they load: one view, two a second, joint positions only. About 35,000 rows a match |
| `cs2_weapon_stats` | One row per Counter-Strike 2 weapon: buy price, kill reward, damage, armour penetration, magazine, fire rate and running speed, from the game's weapon file. Loaded by hand with `make load SOURCE=cs2_weapon_stats`; the deploy does not load it |
| `valve_standings` | One row per ranked roster in each of Valve's global standings (about monthly since August 2024): standing, points, team, five players, region. Loaded by hand with `make load SOURCE=valve_standings` |
| `valve_standings_matches` | One row per match in each roster's details file, for every standings update that lists it (a match repeats until it is six months old) |
| `valve_standings_winnings` | One row per prize in each roster's ten best winnings of the six months before each update |
| `esta_matches`, `esta_rounds`, `esta_kills` | ESTA's 1,558 CS:GO matches (2021 to 2022): one row per match, round and kill, read from the parsed demos (about 4 GB compressed, not stored). Loaded by hand with `make load SOURCE=esta` |
| `cs_poses` (in `lightdash_demo_esports_poses_raw`) | The full body-pose data for five showcase matches: every joint of every player, weapon and glove, 32 times a second, from all ten views. About 71 GB compressed; that dataset is billed on compressed size |

The dataset's video, audio, masks, depth, body poses and camera files are never downloaded.

## Models

| Model | Grain |
|---|---|
| `dim_matches` | Match |
| `dim_weapons` | Weapon |
| `dim_weapon_stats` | Weapon name, with its price, kill reward and handling from the game's weapon file |
| `fct_rounds` | Match and round |
| `fct_round_sides` | Match, round and side: what the side bought, what it spent and whether it won |
| `fct_player_rounds` | Match, round and player |
| `fct_kills` | Kill |
| `fct_grenades` | Grenade thrown |
| `fct_bomb_events` | Bomb planted, defused or exploded |
| `fct_player_positions` | Match, round, player and half second (for the replay) |
| `fct_player_poses` | Match, round, player and quarter second: every joint of the player's skeleton (only matches with poses) |
| `fct_map_cells` | Map, side and square seen from above |
| `dim_teams` | Team name (lower case): the hub for rankings, matches, prize money and CS:GO rounds |
| `fct_team_standings` | Standings update and roster |
| `fct_team_matches` | Match and ranked side, from the first update that lists it, with both sides' points the month before |
| `fct_team_winnings` | Standings update, roster and prize |
| `fct_csgo_round_sides` | ESTA match, round and side, with buy type by the same rule as Counter-Strike 2 |
| `fct_csgo_kills` | ESTA kill |
| `dim_maps` | Map: the hub joining Counter-Strike 2 and CS:GO rounds |
| `dim_buy_types` | Buy type: the hub joining both games' round sides |
| `data_sources` | Raw table, with licence and last load |

## Content

Five dashboards in the "Esports" space: How rounds are won, Economy and buys, Weapons and utility, Teams and the older game, and About the data. The chart and dashboard files in `lightdash/charts` and `lightdash/dashboards` are written by `lightdash/build_content.py` (`uv run python lightdash/build_content.py`), so change the script, not the files. The two custom chart types in `lightdash/chart-types` are uploaded with `lightdash upload --chart-types-only --allow-custom-dependencies`.

The round replay app in `lightdash/apps/round-replay` plays any round from above: pick a map, a match and a round, and watch the ten players move, fight and plant the bomb. It has two views: a flat map over the game's overhead image, and a 3D view you can turn and zoom, where the map is rebuilt in blocks of about 40 cm from the game's own geometry, coloured by height, with roofs and ceilings left off so every floor is visible. Players are simple standing figures that face the way they are looking and show through walls. In the few matches that have body poses loaded (marked "body poses" in the match list), each player is drawn as their recorded skeleton instead. Click a player in the list to make the camera follow them. Lightdash accepts an app of about 5 MB, which is why the 3D maps are blocks and not the full geometry (43 MB).

Tables are joined in the semantic layer, not in dbt. Every table has a `primary_key` and every join a `relationship`, so Lightdash keeps totals right across joins. Kills join the killer's team's buy that round (`fct_round_sides`, as "Killer's team that round"), the weapon's price and handling (`dim_weapon_stats`) and the match. Player rounds join the player's team that round and the match. Rounds and round sides join the match. Valve's standings, ranked matches (team and opponent), prize money and CS:GO rounds join `dim_teams` on the lower-cased team name. `dim_maps` joins Counter-Strike 2 rounds and CS:GO rounds on the map, `dim_buy_types` joins both games' round sides on the buy type, and `dim_weapon_stats` joins both games' kills on the weapon. The kill reward metrics on Kills (`kill_reward_money`, `average_kill_reward`) read the joined weapon's kill reward. `docs/data-roadmap.md` lists other open data that could join and what needs a decision.

## Data notes

- **The matches are anonymous.** There are no team names, player names, dates or tournaments. Players are numbered 1 to 10 within a match, and Player 3 in one match is not Player 3 in another, so nothing here compares a player number across matches. Teams are "Team A" and "Team B" within a match: Team A is whichever team has the lowest-numbered player.
- **Sides, not teams.** T is the attacking side and CT the defending side. Teams swap sides after round 12, so results are reported by side.
- **Rounds can be missing.** The dataset keeps a round only when all ten players' recordings passed its checks. "The round before" is empty when that round was not kept.
- **Round times start when players can move.** Seconds into a round are counted from the end of buy time. Each side's money is recorded both before buying and once buy time ends.
- **Buy type is worked out here.** It counts how many of a side's five players hold a rifle, sniper rifle, SMG, shotgun or machine gun as the round starts: 0 or 1 is saving, 2 or 3 a partial buy, 4 or 5 a full buy. The first round of each half (score 0-0, or adding up to 12) is a pistol round.
- **A kill is a death caused by a player on the other side.** Deaths from the bomb, a fall or a team-mate are not kills. The opening kill is the first kill of the round.
- **Nuke has two floors, one over the other.** The replay draws them side by side in both views, upper floor on the left and lower on the right, and puts each player on the floor they are standing on (below a height of -495 is the lower floor, from the game's own map settings). The map squares on the dashboard still treat Nuke as one layer.
- **Weapon prices are today's.** The weapon file is read as the game is now, so a weapon whose price or kill reward changed in an update after a match shows today's figure. Grenades and knives have a price and kill reward but no handling figures.
- **Weapon names** come from the ids in the dataset's own code. Every knife skin is called "Knife".
