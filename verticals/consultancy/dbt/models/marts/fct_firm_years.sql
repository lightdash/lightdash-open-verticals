-- One row per firm and federal fiscal year (October to September): federal consulting contract obligations to the
-- firm across the four industries, and, for listed firms, revenue over the four calendar quarters in that year.
-- Obligations come from the top 100 recipients per industry and year, so a firm outside the top 100 in an industry
-- shows nothing there.
with federal as (
    select firm_key, fiscal_year, sum(obligations_usd) as federal_obligations_usd
    from {{ ref('stg_usaspending_recipients') }}
    where firm_key is not null
    group by firm_key, fiscal_year
),

revenue as (
    select
        firm_key,
        federal_fiscal_year as fiscal_year,
        sum(revenue_usd) as revenue_usd,
        sum(operating_income_usd) as operating_income_usd,
        count(*) as quarters_reported
    from {{ ref('fct_firm_quarters') }}
    group by firm_key, federal_fiscal_year
)

select
    {{ dbt_utils.generate_surrogate_key(['firm_key', 'fiscal_year']) }} as firm_year_key,
    firm_key,
    fiscal_year,
    federal.federal_obligations_usd,
    if(revenue.quarters_reported = 4, revenue.revenue_usd, null) as revenue_usd,
    if(revenue.quarters_reported = 4, revenue.operating_income_usd, null) as operating_income_usd,
    fiscal_year = {{ current_fiscal_year() }} as is_current_fiscal_year,
    fiscal_year = {{ current_fiscal_year() }} - 1 as is_last_full_fiscal_year
from federal
full outer join revenue using (firm_key, fiscal_year)
where fiscal_year >= 2008
