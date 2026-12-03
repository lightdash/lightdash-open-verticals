select 1
from (select sum(kills) as total from {{ ref('fct_player_rounds') }}) players
cross join (select count(*) as total from {{ ref('fct_kills') }}) kills
where players.total != kills.total
