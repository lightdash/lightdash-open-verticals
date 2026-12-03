-- Welsh Government new dwellings started and completed, one row per area, calendar quarter,
-- sector and stage: the 22 councils (from April 1996) and Wales. The publisher has no quarters
-- for April 2020 to March 2022, which were collected only as yearly totals.
select
    area_code,
    area_name,
    area_level,
    quarter_start as period_start,
    'quarter' as period_type,
    concat(cast(extract(year from quarter_start) as string), '-Q', cast(extract(quarter from quarter_start) as string)) as period_label,
    sector,
    stage,
    dwellings
from {{ source('raw', 'wales_new_dwellings') }}
