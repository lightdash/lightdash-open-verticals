-- Flagging sales cancelled the same day must not add rows.
select line_id
from {{ ref('fct_order_lines') }}
group by line_id
having count(*) > 1
