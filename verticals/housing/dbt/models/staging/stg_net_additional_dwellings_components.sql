-- Net additional dwellings by component, authority and financial year, England
-- only. The main flows that add to net_additions are new_build_completions +
-- net_conversions + net_change_of_use + net_other_gains_and_losses - demolitions
-- (+ adjustment_to_census_2021 where present). The "of which permitted
-- development" components are splits inside those flows: never sum all components.
select
    date(safe_cast(left(financial_year, 4) as int64), 4, 1) as period_start,
    'financial_year' as period_type,
    financial_year as period_label,
    nullif(area_code, '') as area_code,
    nullif(publisher_code, '') as publisher_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')', 'area_level') }} as area_level,
    component,
    safe_cast(value as float64) as value
from {{ source('raw', 'net_additional_dwellings_components') }}
