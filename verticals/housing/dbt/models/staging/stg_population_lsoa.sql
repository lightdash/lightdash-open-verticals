-- ONS mid-year population estimates for every 2021 neighbourhood and year, each the population on
-- 30 June. local_authority_code is as published: on 2021 boundaries up to mid-2021 and 2023 boundaries
-- from mid-2022. Where a year is in two editions the later one is loaded; edition_released says which.
select
    date(year, 6, 30) as period_start,
    'day' as period_type,
    concat('Mid-', cast(year as string)) as period_label,
    year,
    lsoa_code,
    lsoa_name,
    local_authority_code,
    population,
    edition_released
from {{ source('raw', 'population_lsoa') }}
