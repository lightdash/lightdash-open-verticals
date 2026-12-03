select facts.match_id, facts.round_idx, count(distinct positions.player_number) as players
from {{ ref('fct_rounds') }} facts
left join {{ ref('fct_player_positions') }} positions using (match_id, round_idx)
group by 1, 2
having count(distinct positions.player_number) = 0 or count(distinct positions.player_number) > 10
