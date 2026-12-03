-- dim_neighbourhood and agg_neighbourhood each hold the 35,672 2021 neighbourhoods, one row each.
select 'dim_neighbourhood' as model, count(*) as row_count
from {{ ref('dim_neighbourhood') }}
having count(*) != 35672
union all
select 'agg_neighbourhood', count(*)
from {{ ref('agg_neighbourhood') }}
having count(*) != 35672
