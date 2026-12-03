-- ONS house price to workplace earnings ratios, one row per area, measure and
-- price year. The price year ends in September, so 1997 starts on 1 October 1996.
-- Local authorities, regions and countries share one table: use area_level.
select
    date(safe_cast(nullif(year, '') as int64) - 1, 10, 1) as period_start,
    'year_ending_september' as period_type,
    year as period_label,
    nullif(area_code, '') as area_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')') }} as area_level,
    measure,
    basis,
    safe_cast(value as float64) as value
from {{ source('raw', 'ons_affordability') }}
