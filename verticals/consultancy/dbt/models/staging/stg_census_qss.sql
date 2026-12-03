-- Quarterly Services Survey estimates. Values Census withholds or flags as unreliable are empty, with the flag kept.
select
    naics,
    measure,
    quarter,
    is_adjusted,
    value_millions * 1e6 as value_usd,
    nullif(flag, '') as flag
from {{ source('raw', 'census_qss') }}
