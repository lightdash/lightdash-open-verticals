-- One row per map in either game's data: the hub that lets Counter-Strike 2 rounds (CounterStrike-1K) and CS:GO
-- rounds (ESTA) sit side by side in the semantic layer.
with maps as (
    select map, map_name, 'cs2' as game from {{ ref('stg_matches') }}
    union all
    select map, map_name, 'csgo' from {{ ref('stg_esta_matches') }}
)

select
    map,
    any_value(map_name) as map_name,
    countif(game = 'cs2') as cs2_matches,
    countif(game = 'csgo') as csgo_matches,
    countif(game = 'cs2') > 0 and countif(game = 'csgo') > 0 as is_in_both_games
from maps
group by map
