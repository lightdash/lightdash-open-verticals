select match_id, round_idx
from {{ ref('fct_kills') }}
where is_opening_kill
group by 1, 2
having count(*) > 1
