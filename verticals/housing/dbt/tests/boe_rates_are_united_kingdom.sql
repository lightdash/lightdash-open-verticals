-- The Bank of England series are UK-wide.
select area_code, area_name, area_level, count(*) as row_count
from {{ ref('stg_boe_rates') }}
where area_code != 'K02000001' or area_name != 'United Kingdom' or area_level != 'national'
group by 1, 2, 3
