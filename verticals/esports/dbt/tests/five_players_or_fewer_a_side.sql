select match_id, round_idx, side
from {{ ref('fct_player_rounds') }}
group by 1, 2, 3
having count(*) > 5
