-- US imports of AI hardware: one row per month, country of origin and ten digit product code.
with imports as (
    select * from {{ ref('stg_census_imports') }}
),

newest as (
    select max(month) as newest_month from imports
),

-- The countries that sent the most AI hardware in the latest twelve months keep their name in country_group;
-- every other country is grouped, so a chart by month and country stays small enough to draw in full.
main_countries as (
    select imports.country_code
    from imports
    inner join {{ ref('dim_products') }} using (product_code)
    cross join newest
    where date_diff(newest.newest_month, imports.month, month) < 12
    group by imports.country_code
    qualify row_number() over (order by sum(imports.general_value_usd) desc) <= {{ var('main_countries') }}
)

select
    concat(cast(imports.month as string), '-', imports.country_code, '-', imports.product_code) as import_id,
    imports.month,
    date_trunc(imports.month, quarter) as quarter,
    date_add(date_trunc(imports.month, quarter), interval 2 month) <= newest.newest_month as is_in_whole_quarter,
    extract(year from imports.month) as year,
    date_diff(newest.newest_month, imports.month, month) as months_ago,
    case
        when date_diff(newest.newest_month, imports.month, month) < 12 then 'Latest 12 months'
        when date_diff(newest.newest_month, imports.month, month) < 24 then 'The 12 months before'
    end as period,
    imports.month = newest.newest_month as is_latest_month,
    date_sub(newest.newest_month, interval 12 * div(date_diff(newest.newest_month, imports.month, month), 12) month)
        as twelve_months_to,
    date_diff(newest.newest_month, date '{{ var("first_month") }}', month) - date_diff(newest.newest_month, imports.month, month) >= 0
        and div(date_diff(newest.newest_month, imports.month, month), 12)
            < div(date_diff(newest.newest_month, date '{{ var("first_month") }}', month) + 1, 12)
        as is_in_whole_twelve_months,
    imports.country_code,
    coalesce(
        country_names.country,
        replace(replace(replace(initcap(imports.census_country_name), ' And ', ' and '), ' Of ', ' of '), ' The ', ' the ')
    ) as country,
    if(main_countries.country_code is null, 'Other countries',
        coalesce(country_names.country, replace(replace(replace(initcap(imports.census_country_name), ' And ', ' and '), ' Of ', ' of '), ' The ', ' the '))
    ) as country_group,
    case
        when imports.country_code = '2010' then 'North America'  -- Mexico, which Census lists with Central America
        when left(imports.country_code, 1) = '1' then 'North America'
        when left(imports.country_code, 1) = '2' then 'Central America and the Caribbean'
        when left(imports.country_code, 1) = '3' then 'South America'
        when left(imports.country_code, 1) = '4' then 'Europe'
        when left(imports.country_code, 1) = '5' then 'Asia'
        when left(imports.country_code, 1) = '6' then 'Australia and Oceania'
        when left(imports.country_code, 1) = '7' then 'Africa'
    end as region,
    imports.product_code,
    products.product_description,
    products.product,
    products.category,
    products.product_order,
    imports.general_value_usd as import_value_usd,
    imports.consumption_value_usd as dutiable_value_usd,
    imports.calculated_duty_usd as duty_usd,
    if(imports.quantity_unit = 'NO', imports.quantity, null) as units,
    if(imports.quantity_unit = 'NO' and imports.quantity > 0, imports.general_value_usd, null) as import_value_with_units_usd
from imports
inner join {{ ref('dim_products') }} products using (product_code)
left join {{ ref('country_names') }} country_names on imports.census_country_name = country_names.census_name
left join main_countries using (country_code)
cross join newest
