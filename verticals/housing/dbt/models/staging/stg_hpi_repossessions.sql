-- HM Land Registry repossession sales by month. Regions, England and Wales
-- only, no local authorities. The England row is a country total.
select
    safe.parse_date('%d/%m/%Y', nullif(date, '')) as period_start,
    'month' as period_type,
    date as period_label,
    nullif(area_code, '') as area_code,
    region_name as area_name,
    {{ area_level('nullif(area_code, \'\')') }} as area_level,
    safe_cast(sales_volume as int64) as sales_volume
from {{ source('raw', 'hpi_repossessions') }}
