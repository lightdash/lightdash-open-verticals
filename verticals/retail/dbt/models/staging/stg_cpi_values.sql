select
    cdid,
    series,
    month_start,
    value
from {{ source('raw', 'cpi_values') }}
