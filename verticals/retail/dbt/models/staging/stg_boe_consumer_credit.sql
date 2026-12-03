select
    series_code,
    product,
    measure,
    adjustment,
    month_start,
    value_millions
from {{ source('raw', 'boe_consumer_credit') }}
