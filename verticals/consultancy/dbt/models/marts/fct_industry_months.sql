-- One row per industry and month: BLS jobs, pay and prices, and federal contract obligations.
with bls as (
    select
        naics,
        month,
        max(if(measure = 'employees_thousands', value * 1000, null)) as employees,
        max(if(measure = 'average_hourly_earnings', value, null)) as average_hourly_earnings,
        max(if(measure = 'producer_price_index', value, null)) as producer_price_index,
        logical_or(is_preliminary) as is_preliminary
    from {{ ref('stg_bls_industry') }}
    group by naics, month
),

federal as (
    select naics, month, obligations_usd from {{ ref('stg_usaspending_months') }}
),

joined as (
    select
        coalesce(bls.naics, federal.naics) as naics,
        coalesce(bls.month, federal.month) as month,
        bls.employees,
        bls.average_hourly_earnings,
        bls.producer_price_index,
        coalesce(bls.is_preliminary, false) as is_preliminary,
        federal.obligations_usd as federal_obligations_usd
    from bls
    full outer join federal using (naics, month)
)

select
    concat(joined.naics, '-', cast(joined.month as string)) as industry_month_key,
    joined.*,
    prior.employees as employees_year_before,
    prior.average_hourly_earnings as average_hourly_earnings_year_before,
    prior.producer_price_index as producer_price_index_year_before,
    date_trunc(joined.month, quarter) as quarter,
    joined.month < date_trunc(current_date(), month) as is_complete_month,
    if(joined.employees is not null, joined.month, null) as jobs_month,
    if(joined.average_hourly_earnings is not null, joined.month, null) as pay_month
from joined
left join joined prior
    on prior.naics = joined.naics and prior.month = date_sub(joined.month, interval 1 year)
