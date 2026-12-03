-- ONS rent quartiles by bedroom count. A 12-month snapshot: the publisher says
-- the months are not comparable with each other, so never chart them as a trend.
select
    safe.parse_date('%Y-%m-%d', nullif(time_period, '')) as period_start,
    'month' as period_type,
    time_period as period_label,
    nullif(area_code, '') as area_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')') }} as area_level,
    region_or_country_name,
    * except (time_period, area_code, area_name, region_or_country_name)
from {{ source('raw', 'ons_rent_quartiles') }}
