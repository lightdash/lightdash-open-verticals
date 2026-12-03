-- One row per revenue figure reported for an AI lab, as Epoch AI records it. Most are from press reports, so each
-- carries Epoch's confidence level and the kind of source. Joins the lab and the quarter hub in the semantic layer.
with reports as (
    select * from {{ ref('stg_epoch_ai_company_revenue') }}
),

marked as (
    select
        *,
        annualised_revenue_usd is not null and scope = 'Full company' as is_whole_company_run_rate
    from reports
)

select
    report_id,
    company,
    observed_on,
    date_trunc(observed_on, quarter) as quarter,
    extract(year from observed_on) as year,
    annualised_revenue_usd,
    coalesce(annualised_revenue_type, concat('Revenue for the ', lower(period_type))) as revenue_kind,
    scope,
    period_revenue_usd,
    period_type,
    coalesce(confidence, 'Not given') as confidence,
    coalesce(source_type, 'Not given') as source_type,
    coalesce(source_type, '') like '%Company disclosure%' as is_company_disclosure,
    is_whole_company_run_rate,
    is_whole_company_run_rate
        and observed_on = max(if(is_whole_company_run_rate, observed_on, null)) over (partition by company)
        as is_latest_run_rate,
    reported_on,
    source_url
from marked
