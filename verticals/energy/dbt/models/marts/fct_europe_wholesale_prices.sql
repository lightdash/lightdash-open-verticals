-- One row per European country and month: the average day-ahead wholesale electricity price in euros per MWh, from
-- Ember. The current month is in the file while it is still running, so it is flagged as not complete.
with latest as (
    select max(month_start) as month_start
    from {{ ref('stg_ember_wholesale_prices_monthly') }}
    where month_start < date_trunc(current_date(), month)
)

select
    p.country_code,
    p.month_start,
    p.price_eur_per_mwh,
    p.month_start < date_trunc(current_date(), month) as is_complete_month,
    p.month_start between date_sub(latest.month_start, interval 11 month) and latest.month_start as is_in_latest_12_months,
    p.month_start = latest.month_start as is_latest_complete_month
from {{ ref('stg_ember_wholesale_prices_monthly') }} p
cross join latest
