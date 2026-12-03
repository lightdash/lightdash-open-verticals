-- ONS mid-year population estimates for every UK area and year (sheet MYE4), each the population on
-- 30 June. Rows are the UK, Great Britain, England and Wales, the four countries, regions, counties and
-- authorities; levels overlap, so filter on area_level and never sum across levels or years. Country and
-- region names are in capitals as published.
select
    date(year, 6, 30) as period_start,
    'day' as period_type,
    concat('Mid-', cast(year as string)) as period_label,
    year,
    area_code,
    area_name,
    geography,
    {{ area_level('area_code') }} as area_level,
    population
from {{ source('raw', 'population_local_authority') }}
