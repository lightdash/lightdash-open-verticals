-- One row per reported revenue figure for an AI lab.
select
    report_id,
    company,
    observed_on,
    annualised_revenue_usd,
    nullif(annualised_revenue_type, '') as annualised_revenue_type,
    scope,
    period_revenue_usd,
    nullif(period_type, '') as period_type,
    nullif(confidence, '') as confidence,
    nullif(source_type, '') as source_type,
    reported_on,
    nullif(source_url, '') as source_url
from {{ source('raw', 'epoch_ai_company_revenue') }}
