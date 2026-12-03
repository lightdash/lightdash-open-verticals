-- Federal contract obligations by awarding agency, consulting industry and federal fiscal year.
select
    {{ dbt_utils.generate_surrogate_key(['naics', 'fiscal_year', 'agency_name']) }} as agency_year_key,
    naics,
    fiscal_year,
    agency_name as agency,
    agency_code,
    obligations_usd,
    fiscal_year = {{ current_fiscal_year() }} as is_current_fiscal_year,
    fiscal_year = {{ current_fiscal_year() }} - 1 as is_last_full_fiscal_year
from {{ ref('stg_usaspending_agencies') }}
