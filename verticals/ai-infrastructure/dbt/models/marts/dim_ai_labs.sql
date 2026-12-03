-- One row per AI lab Epoch AI tracks. Joins each lab's reported revenue and funding rounds in the semantic layer.
select
    company,
    company_type,
    product_domains,
    founded_on,
    total_equity_funding_usd,
    company in ('OpenAI', 'Anthropic') as is_largest_lab
from {{ ref('stg_epoch_ai_companies') }}
