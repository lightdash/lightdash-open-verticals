-- A player dies at most once in a round. Deaths before the round starts (players are reset when teams swap
-- sides) do not count.
select match_id, round_idx, player_number, deaths
from {{ ref('fct_player_rounds') }}
where deaths > 1
