-- Empty homes on the council tax list by area and October count, England only (live table 615).
-- One row per area, count and measure: all_vacant (every empty home) or long_term_vacant (empty
-- and substantially unfurnished for more than six months, a part of all_vacant). England, the
-- regions and the authorities sit side by side: filter on area_level before summing.
select
    date(extract(year from count_date), 1, 1) as period_start,
    'calendar_year' as period_type,
    cast(extract(year from count_date) as string) as period_label,
    count_date,
    nullif(area_code, '') as area_code,
    area_name,
    {{ area_level('nullif(area_code, \'\')', 'area_level') }} as area_level,
    measure,
    value
from {{ source('raw', 'vacant_dwellings') }}
