-- One row per month and Taiwanese company from January 2015: TSMC, the AI server makers and ASE. Revenue is reported
-- in New Taiwan dollars and is also given in US dollars at the month's average Federal Reserve H.10 rate, so it can sit
-- beside the US companies' revenue and spending. Joins the quarter hub on the quarter in the semantic layer.
with revenue as (
    select * from {{ ref('stg_twse_monthly_revenue') }}
),

rates as (
    select date_trunc(rate_date, month) as month, avg(twd_per_usd) as twd_per_usd
    from {{ ref('stg_fed_twd_rate') }}
    group by 1
),

newest as (
    select max(month) as month from revenue where company_code = '2330'
),

converted as (
    select
        revenue.month,
        revenue.company_code,
        revenue.company,
        revenue.revenue_twd,
        rates.twd_per_usd,
        revenue.revenue_twd / rates.twd_per_usd as revenue_usd
    from revenue
    left join rates using (month)
)

select
    format_date('%Y-%m', this_month.month) || '-' || this_month.company_code as company_month_id,
    this_month.month,
    date_trunc(this_month.month, quarter) as quarter,
    extract(year from this_month.month) as year,
    this_month.company_code,
    this_month.company,
    case when this_month.company_code = '2330' then 'TSMC'
         when this_month.company_code = '3711' then 'Chip packaging'
         else 'AI server makers' end as kind,
    this_month.revenue_twd,
    this_month.twd_per_usd,
    this_month.revenue_usd,
    year_before.revenue_twd as revenue_twd_year_before,
    year_before.revenue_usd as revenue_usd_year_before,
    this_month.month = newest.month as is_latest_month,
    -- a quarter is whole once its last month is out: before the quarter holding the month after the newest
    date_trunc(this_month.month, quarter) < date_trunc(date_add(newest.month, interval 1 month), quarter) as is_in_whole_quarter
from converted this_month
cross join newest
left join converted year_before
    on year_before.company_code = this_month.company_code
    and year_before.month = date_sub(this_month.month, interval 12 month)
