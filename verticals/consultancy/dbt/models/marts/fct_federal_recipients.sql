-- The largest federal contract recipients for each consulting industry and federal fiscal year (top 100 by obligations).
select
    {{ dbt_utils.generate_surrogate_key(['naics', 'fiscal_year', 'recipient_id']) }} as recipient_year_key,
    naics,
    fiscal_year,
    rank,
    initcap(recipient_name) as recipient,
    recipient_uei,
    obligations_usd,
    firm_key,
    fiscal_year = {{ current_fiscal_year() }} as is_current_fiscal_year,
    fiscal_year = {{ current_fiscal_year() }} - 1 as is_last_full_fiscal_year
from {{ ref('stg_usaspending_recipients') }}
