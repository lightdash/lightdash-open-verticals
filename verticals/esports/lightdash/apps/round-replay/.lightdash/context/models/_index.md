# Semantic layer — 11 models

Every model in this project is listed below, most-queried first. Read
only the model files you need — never the whole directory. To locate a
field whose model you do not know, Grep this directory for its name.
Mind the YAML shape: dimensions are `- name:` list entries under
`columns:`, but metrics are mapping keys under `meta.metrics:` — a
grep for `- name:` enumerates only dimensions, never metrics.
A `filters=` marker means the model declares model-level filters
(required/default/sql_filter) that affect every query against it —
read that model file before querying it.
A `urls=N` marker means N of the model's fields declare `urls:` —
link patterns whose values MUST render as links: `${value.raw}` is
the cell's raw value; `${row.<model>.<field>.raw}` references
another field in the same row (include that field in the query).
Check the marked model file before displaying any of its fields,
including fields queried through a join.

name  file  dims/metrics  joins  [filters]  [urls]  description
fct_round_sides  fct_round_sides.yml  dims=22 metrics=5  joins=-  Two rows per round, one for each side: what the side bought, whether it got the first kill and whether it won. Attackers
fct_rounds  fct_rounds.yml  dims=21 metrics=6  joins=-  One row per round in the dataset: who won, how it ended, how long it took and whether the bomb went down. Attackers (T) 
fct_kills  fct_kills.yml  dims=21 metrics=5  joins=-  One row per kill: a death caused by a player on the other side. Deaths from the bomb, a fall or a team-mate are left out
data_sources  data_sources.yml  dims=10 metrics=0  joins=-  One row per raw table: where it comes from, its licence and attribution, and when it was last loaded.
fct_grenades  fct_grenades.yml  dims=9 metrics=2  joins=-  One row per grenade thrown.
fct_map_cells  fct_map_cells.yml  dims=6 metrics=4  joins=-  Each map cut into squares seen from above, with how long each side's players stood in a square and the kills and deaths 
dim_matches  dim_matches.yml  dims=7 metrics=1  joins=-  One row per match. Matches are anonymous: no teams, players, dates or tournaments. Each gets a label such as "Mirage mat
dim_weapons  dim_weapons.yml  dims=4 metrics=0  joins=-  One row per weapon id, with a readable name and type.
fct_bomb_events  fct_bomb_events.yml  dims=5 metrics=1  joins=-  One row each time the bomb is planted, defused or explodes.
fct_player_positions  fct_player_positions.yml  dims=15 metrics=0  joins=-  Where each player was, twice a second, through every round. Used by the round replay.
fct_player_rounds  fct_player_rounds.yml  dims=15 metrics=5  joins=-  One row per player per round. Players are numbers 1 to 10 within a match and have no names: Player 3 in one match is not
