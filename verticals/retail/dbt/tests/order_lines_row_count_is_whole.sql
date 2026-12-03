-- 1,067,371 published rows less the 22,523 counted twice is 1,044,848. A count outside this band means the load
-- was cut short or the overlap rule stopped working.
select count(*) as line_count
from {{ ref('fct_order_lines') }}
having count(*) not between 1040000 and 1050000
