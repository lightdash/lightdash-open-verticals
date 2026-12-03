select
    series_group,
    series,
    week_ending,
    value
from {{ source('raw', 'footfall_values') }}
