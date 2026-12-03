-- Dwelling starts and completions by tenure, authority and period, England only,
-- from the building control returns. Counts are rounded to the nearest 10 and
-- undercount against net additional dwellings. The publisher lists some councils
-- twice in a period and before about 1992 Milton Keynes, Peterborough and
-- Warrington appear twice at level local_authority: keep publisher_code to tell
-- the rows apart. Rows with no ONS code cannot be mapped to a current authority.
-- Quarters are calendar quarters.
select
    case period_type
        when 'financial_year' then date(safe_cast(left(period, 4) as int64), 4, 1)
        when 'quarter' then date(
            safe_cast(left(period, 4) as int64),
            (safe_cast(right(period, 1) as int64) - 1) * 3 + 1,
            1
        )
    end as period_start,
    period_type,
    period as period_label,
    nullif(area_code, '') as area_code,
    nullif(publisher_code, '') as publisher_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')', 'area_level') }} as area_level,
    tenure,
    stage,
    safe_cast(value as int64) as value
from {{ source('raw', 'house_building') }}
