-- Scottish Government new build starts, completions and housing association approvals, one row
-- per area, calendar quarter, sector and stage: the 32 council areas and Scotland. For sector
-- `all`, starts add private and council starts to housing association approvals, as published.
select
    area_code,
    area_name,
    if(area_level = 'council', 'local_authority', area_level) as area_level,
    quarter_start as period_start,
    'quarter' as period_type,
    concat(cast(extract(year from quarter_start) as string), '-Q', cast(extract(quarter from quarter_start) as string)) as period_label,
    sector,
    stage,
    dwellings
from {{ source('raw', 'scot_new_build') }}
