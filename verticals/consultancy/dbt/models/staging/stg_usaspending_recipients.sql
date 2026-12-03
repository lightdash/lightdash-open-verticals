-- Each recipient with the firm it belongs to, if any (seed firm_recipients).
select
    r.naics,
    r.fiscal_year,
    r.rank,
    r.recipient_name,
    r.recipient_uei,
    r.recipient_id,
    r.obligations_usd,
    m.firm_key
from {{ source('raw', 'usaspending_recipients') }} r
left join {{ ref('firm_recipients') }} m
    on regexp_contains(upper(r.recipient_name), m.pattern)
    and r.fiscal_year between m.first_fiscal_year and m.last_fiscal_year
