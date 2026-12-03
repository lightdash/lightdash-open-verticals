-- One row per funding round of an AI lab, as Epoch AI records it, with its confidence level. Rounds still in
-- discussion have no close date. Joins the lab and the quarter hub in the semantic layer.
select
    round_id,
    company,
    closed_on,
    date_trunc(closed_on, quarter) as quarter,
    extract(year from closed_on) as year,
    status,
    status = 'Closed' as is_closed,
    round_type,
    equity_usd,
    debt_usd,
    valuation_post_money_usd,
    coalesce(confidence, 'Not given') as confidence,
    reported_on,
    source_url
from {{ ref('stg_epoch_ai_company_funding') }}
