-- One row per month, US state and sector, as the EIA publishes it, with revenue in dollars rather than thousands.
select
    month,
    state_code,
    lower(data_status) as data_status,
    sector,
    revenue_thousand_usd * 1000 as revenue_usd,
    sales_mwh,
    customers,
    price_cents_per_kwh
from {{ source('raw', 'eia_electricity_sales') }}
