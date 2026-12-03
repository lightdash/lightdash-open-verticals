select
    cdid,
    title,
    unit,
    month_label,
    month_start,
    value
from {{ source('raw', 'ons_series_values') }}
