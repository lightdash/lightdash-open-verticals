-- Every ONS Retail Sales Index series as published, for looking up a figure the other tables do not carry.
select
    cdid,
    title,
    unit,
    month_start,
    value
from {{ ref('stg_ons_series_values') }}
