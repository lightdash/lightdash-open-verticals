-- Planning decisions by development type (PS2) by authority and calendar quarter,
-- England only. The raw table keeps about 976,000 empty values: they are dropped
-- here. row_part (1 or 2) separates 49 pairs of rows that share a code and name;
-- both parts are level other. Specific development types add up to the published
-- totals only from 2000 Q1.
select
    date(
        safe_cast(left(quarter, 4) as int64),
        (safe_cast(right(quarter, 1) as int64) - 1) * 3 + 1,
        1
    ) as period_start,
    'quarter' as period_type,
    quarter as period_label,
    nullif(lpacd, '') as area_code,
    lpanm as area_name,
    {{ area_level('nullif(lpacd, \'\')', 'area_level') }} as area_level,
    region as region_name,
    row_part,
    development_type,
    measure,
    safe_cast(value as int64) as value
from {{ source('raw', 'planning_decisions_by_type') }}
where value is not null
