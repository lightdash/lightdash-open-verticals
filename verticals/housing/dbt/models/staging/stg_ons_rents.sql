-- ONS private rental prices, one row per month and area. Wide: average rent and
-- index by bedroom count and by property type. Northern Ireland areas have no code.
select
    safe.parse_date('%Y-%m-%d', nullif(time_period, '')) as period_start,
    'month' as period_type,
    time_period as period_label,
    nullif(area_code, '') as area_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')') }} as area_level,
    region_or_country_name,
    safe_cast(`index` as float64) as rent_index,
    * except (time_period, area_code, area_name, region_or_country_name, `index`)
from {{ source('raw', 'ons_rents') }}
