-- One row per working day with a rate: New Taiwan dollars per US dollar.
select
    rate_date,
    twd_per_usd
from {{ source('raw', 'fed_twd_rate') }}
where twd_per_usd is not null
