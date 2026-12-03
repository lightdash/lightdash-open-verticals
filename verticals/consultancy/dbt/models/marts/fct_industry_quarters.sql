-- One row per industry and quarter: Census revenue (and who pays it), BLS jobs, pay and prices averaged over the
-- quarter, and federal contract obligations summed over it. Revenue is not seasonally adjusted, so compare a quarter
-- with the same quarter a year before.
with qss as (
    select
        naics,
        quarter,
        max(if(measure = 'revenue', value_usd, null)) as revenue_usd,
        max(if(measure = 'expenses', value_usd, null)) as expenses_usd,
        max(if(measure = 'revenue_from_businesses', value_usd, null)) as revenue_from_businesses_usd,
        max(if(measure = 'revenue_from_governments', value_usd, null)) as revenue_from_governments_usd,
        max(if(measure = 'revenue_from_households', value_usd, null)) as revenue_from_households_usd
    from {{ ref('stg_census_qss') }}
    where not is_adjusted and naics in (select naics from {{ ref('industries') }})
    group by naics, quarter
),

months as (
    select
        naics,
        quarter,
        count(employees) as months_of_jobs,
        avg(employees) as employees,
        avg(average_hourly_earnings) as average_hourly_earnings,
        avg(producer_price_index) as producer_price_index,
        count(federal_obligations_usd) as months_of_federal,
        sum(federal_obligations_usd) as federal_obligations_usd
    from {{ ref('fct_industry_months') }}
    group by naics, quarter
),

joined as (
    select
        coalesce(qss.naics, months.naics) as naics,
        coalesce(qss.quarter, months.quarter) as quarter,
        qss.revenue_usd,
        qss.expenses_usd,
        qss.revenue_from_businesses_usd,
        qss.revenue_from_governments_usd,
        qss.revenue_from_households_usd,
        months.employees,
        months.average_hourly_earnings,
        months.producer_price_index,
        if(months.months_of_federal = 3 and coalesce(qss.quarter, months.quarter) < date_trunc(current_date(), quarter), months.federal_obligations_usd, null) as federal_obligations_usd,
        coalesce(months.months_of_jobs, 0) = 3 as has_whole_quarter_of_jobs
    from qss
    full outer join months using (naics, quarter)
)

select
    concat(joined.naics, '-', cast(joined.quarter as string)) as industry_quarter_key,
    joined.*,
    prior.revenue_usd as revenue_year_before_usd,
    prior.employees as employees_year_before,
    joined.revenue_usd is not null as has_revenue
from joined
left join joined prior
    on prior.naics = joined.naics and prior.quarter = date_sub(joined.quarter, interval 1 year)
where joined.quarter >= '2006-01-01'
