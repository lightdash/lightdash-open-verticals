-- ONS Annual Survey of Hours and Earnings, gross annual pay by workplace area.
-- Years before 2012 use old three-digit council codes, not ONS codes. The loader's own
-- check counts a three-digit code as a council, so those rows are level local_authority
-- (and show as unmapped in int_local_authority_current). Two-digit codes are counties and
-- stay other. Aggregate rows before 2016 and Not Classified have no code.
select
    date(safe_cast(nullif(year, '') as int64), 1, 1) as period_start,
    'calendar_year' as period_type,
    year as period_label,
    nullif(area_code, '') as area_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')', "if(regexp_contains(area_code, r'^\\d{3}$'), 'local_authority', null)") }} as area_level,
    measure,
    safe_cast(value as float64) as value,
    is_provisional
from {{ source('raw', 'ashe_earnings') }}
