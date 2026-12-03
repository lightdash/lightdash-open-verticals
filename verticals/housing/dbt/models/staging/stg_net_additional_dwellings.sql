-- Net additional dwellings (the primary measure of housing supply) by authority
-- and financial year, England only. Counties, England and group rows sit beside
-- the authorities: filter on area_level before summing.
select
    date(safe_cast(left(financial_year, 4) as int64), 4, 1) as period_start,
    'financial_year' as period_type,
    financial_year as period_label,
    nullif(area_code, '') as area_code,
    nullif(publisher_code, '') as publisher_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')', 'area_level') }} as area_level,
    safe_cast(value as float64) as net_additional_dwellings
from {{ source('raw', 'net_additional_dwellings') }}
