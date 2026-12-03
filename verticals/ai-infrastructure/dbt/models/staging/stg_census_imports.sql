-- One row per month, country of origin and ten digit product code, as Census publishes it.
select
    month,
    country_code,
    country_name as census_country_name,
    product_code,
    product_description,
    general_value_usd,
    consumption_value_usd,
    calculated_duty_usd,
    quantity,
    nullif(quantity_unit, '') as quantity_unit
from {{ source('raw', 'census_imports') }}
