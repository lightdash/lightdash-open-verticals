-- One row per month and kind of building, as Census publishes it, in dollars rather than millions.
select
    month,
    category,
    category_order,
    value_millions_usd * 1000000 as value_usd,
    annual_rate_millions_usd * 1000000 as annual_rate_usd,
    nullif(release_status, '') as release_status
from {{ source('raw', 'census_construction') }}
