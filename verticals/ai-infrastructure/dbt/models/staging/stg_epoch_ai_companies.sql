-- One row per AI lab Epoch AI tracks.
select
    company,
    company_type,
    product_domains,
    founded_on,
    total_equity_funding_usd
from {{ source('raw', 'epoch_ai_companies') }}
