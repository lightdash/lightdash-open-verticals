-- One row per funding round of an AI lab.
select
    round_id,
    company,
    closed_on,
    status,
    nullif(round_type, '') as round_type,
    equity_usd,
    debt_usd,
    valuation_post_money_usd,
    nullif(confidence, '') as confidence,
    reported_on,
    nullif(source_url, '') as source_url
from {{ source('raw', 'epoch_ai_company_funding') }}
