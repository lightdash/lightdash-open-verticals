-- Planning application statistics (PS1) by authority and calendar quarter,
-- England only. Codes mix ONS codes with old ministry codes. National parks,
-- development corporations and parts of authorities inside a park are level other.
-- Counts are as published; one column per measure, 100 or so in all.
select
    date(
        safe_cast(left(quarter, 4) as int64),
        (safe_cast(right(quarter, 1) as int64) - 1) * 3 + 1,
        1
    ) as period_start,
    'quarter' as period_type,
    quarter as period_label,
    f_year as financial_year_label,
    nullif(lpacd, '') as area_code,
    lpanm as area_name,
    {{ area_level('nullif(lpacd, \'\')', 'area_level') }} as area_level,
    region as region_name,
    * except (region, lpanm, lpacd, quarter, area_level, f_year)
from {{ source('raw', 'planning_decisions') }}
