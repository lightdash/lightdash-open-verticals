-- Consumer price index for all items, electricity and gas, by month, with the change on a year earlier.
select
    month_start,
    series,
    index_2015,
    safe_divide(index_2015, lag(index_2015, 12) over (partition by series order by month_start)) - 1 as annual_change
from {{ ref('stg_ons_consumer_prices') }}
