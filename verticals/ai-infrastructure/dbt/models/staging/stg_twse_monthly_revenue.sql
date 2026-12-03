-- One row per month and Taiwanese company, revenue in New Taiwan dollars rather than thousands.
select
    month,
    company_code,
    company,
    revenue_thousand_twd * 1000 as revenue_twd
from {{ source('raw', 'twse_monthly_revenue') }}
