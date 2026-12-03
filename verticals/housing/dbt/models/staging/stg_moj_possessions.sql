-- Ministry of Justice possession claims and orders by local authority and
-- quarter. Zero counts are absent rows. Code 1000 is not an authority: it is the
-- publisher's placeholder for court records it could not assign to one (name, county and
-- region all read "Not Identified", 1,772 rows in every year). Six rows have no code and
-- no names. Both stay level other, and the warn test counts them. Older quarters use
-- councils since abolished.
select
    date(year, (safe_cast(right(quarter, 1) as int64) - 1) * 3 + 1, 1) as period_start,
    'quarter' as period_type,
    concat(cast(year as string), ' ', quarter) as period_label,
    year,
    quarter,
    nullif(la_code, '') as area_code,
    nullif(local_authority, '') as area_name,
    {{ area_level('nullif(la_code, \'\')') }} as area_level,
    county_ua,
    region as region_name,
    possession_type,
    possession_action,
    safe_cast(value as int64) as value
from {{ source('raw', 'moj_possessions') }}
