-- Average council tax by authority and financial year, England only. Police, fire,
-- combined authority and county precepts sit beside the billing authorities:
-- filter on area_level before summing. England's own row has code TE or none and
-- level country.
select
    date(safe_cast(left(financial_year, 4) as int64), 4, 1) as period_start,
    'financial_year' as period_type,
    financial_year as period_label,
    nullif(area_code, '') as area_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')', 'area_level') }} as area_level,
    area_level as publisher_area_level,
    measure,
    safe_cast(value as float64) as value
from {{ source('raw', 'council_tax_levels') }}
