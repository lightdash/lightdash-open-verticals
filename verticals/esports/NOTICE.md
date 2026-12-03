# Data notice

The MIT licence in this repo covers the code only: the loaders, dbt models, charts, dashboards and app.

The data is not covered by it. This project loads CounterStrike-1K, which its author releases for non-commercial research under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), to the extent of the authors' rights. No dataset files are stored in this repo.

- Source: CounterStrike-1K by Anirudhh Ramesh, https://arnieramesh.com/counterstrike/dataset/. Released for non-commercial research under CC BY-NC 4.0.
- Counter-Strike 2, its maps, models, and game assets remain Valve's property.

## Map images

The overhead map images in `lightdash/apps/round-replay/src/assets/radars` are from Counter-Strike 2's game files, as packaged by the awpy project's data release 2000951. The 3D map files in `lightdash/apps/round-replay/src/assets/meshes` are the game's collision geometry from the same release, rebuilt in small blocks by `scripts/build_map_meshes.py`. Both are Valve's property or derived from it, are used here to show player positions, and are not covered by the MIT licence.

## Weapon figures

Weapon prices, kill rewards and handling are read from Counter-Strike 2's `weapons.vdata`, via SteamDatabase's GameTracking-CS2 copy of the game files. The file remains Valve's property. Lightdash confirmed on 2026-12-03 that the project may use these figures.

## Valve's regional standings

Team rankings, the matches behind them and prize winnings come from Valve's public repository https://github.com/ValveSoftware/counter-strike_regional_standings, whose files credit HLTV.org for the event data. The repository states no licence. Included at Lightdash's discretion, 2026-12-03. Credit: "Counter-Strike regional standings by Valve; event data provided by HLTV.org".

## ESTA

Professional CS:GO matches from 2021 and 2022 come from ESTA (Esports Trajectories and Actions) by Peter Xenopoulos and contributors, https://github.com/pnxenopoulos/esta, under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Included at Lightdash's discretion, 2026-12-03. ShareAlike applies: the tables built from ESTA and the charts that show them are adapted material and are offered under CC BY-SA 4.0, with credit to ESTA. ESTA's matches were listed from HLTV.org; CS:GO remains Valve's property.
