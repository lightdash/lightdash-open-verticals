-- Department of Finance new dwelling starts and completions for Northern Ireland's eleven
-- councils, one row per council, calendar quarter and stage, from April 2015.
select
    area_code,
    area_name,
    'local_authority' as area_level,
    quarter_start as period_start,
    'quarter' as period_type,
    concat(cast(extract(year from quarter_start) as string), '-Q', cast(extract(quarter from quarter_start) as string)) as period_label,
    stage,
    dwellings
from {{ source('raw', 'ni_new_dwellings') }}
