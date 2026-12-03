-- Two rounds of one match never share a number.
select match_id, round_number
from {{ ref('fct_rounds') }}
group by 1, 2
having count(*) > 1
