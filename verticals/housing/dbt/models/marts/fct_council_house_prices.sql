-- Sales and the spread of prices by council and calendar year, for all four nations, one row per
-- council and year. Each nation comes from its own publisher, counted the closest way to the
-- others that open data allows:
-- * England and Wales: our count and exact quartiles of standard-category sales in HM Land
--   Registry Price Paid Data (market-value sales of single homes, the basis the ONS uses), by
--   date of sale, placed in today's authorities. The current year is still filling in.
-- * Scotland: Registers of Scotland's market-value residential sales, by date of registration
--   (a few weeks after the sale), 2004 onwards.
-- * Northern Ireland: Land & Property Services' verified residential sales, by date of sale,
--   2005 onwards.
-- Medians and quartiles are not additive: compare councils, never add them up. is_complete_year
-- is false for a year whose sales are still being registered (England and Wales only).
-- is_latest_year marks each nation's newest complete year.
with england_and_wales as (
    select
        local_authority_code,
        extract(year from sale_date) as year,
        count(*) as sales,
        any_value(lower_quartile) as lower_quartile_price_gbp,
        any_value(median) as median_price_gbp,
        avg(price_gbp) as mean_price_gbp,
        any_value(upper_quartile) as upper_quartile_price_gbp
    from (
        select
            local_authority_code,
            sale_date,
            price_gbp,
            percentile_cont(price_gbp, 0.25) over (partition by local_authority_code, extract(year from sale_date)) as lower_quartile,
            percentile_cont(price_gbp, 0.5) over (partition by local_authority_code, extract(year from sale_date)) as median,
            percentile_cont(price_gbp, 0.75) over (partition by local_authority_code, extract(year from sale_date)) as upper_quartile
        from {{ ref('fct_sales') }}
        where has_geography and sale_category = 'Standard'
    )
    group by 1, 2
),

complete_sales_years as (
    select extract(year from sale_month) as year
    from {{ ref('fct_sales') }}
    group by 1
    having count(distinct sale_month) = 12
),

unioned as (
    select
        local_authority_code,
        year,
        'HM Land Registry Price Paid Data, standard sales' as source,
        'date of sale' as dated_by,
        sales,
        lower_quartile_price_gbp,
        median_price_gbp,
        mean_price_gbp,
        upper_quartile_price_gbp,
        year in (select year from complete_sales_years) as is_complete_year
    from england_and_wales

    union all

    select
        area_code,
        year,
        'Registers of Scotland, market-value residential sales',
        'date of registration',
        sales,
        lower_quartile_price_gbp,
        median_price_gbp,
        mean_price_gbp,
        upper_quartile_price_gbp,
        true
    from {{ ref('stg_ros_house_prices') }}
    where area_level = 'local_authority'

    union all

    select
        area_code,
        year,
        'Land & Property Services, verified residential sales',
        'date of sale',
        sales,
        lower_quartile_price_gbp,
        median_price_gbp,
        mean_price_gbp,
        upper_quartile_price_gbp,
        true
    from {{ ref('stg_ni_house_prices') }}
)

select
    unioned.local_authority_code,
    authorities.country,
    unioned.year,
    date(unioned.year, 1, 1) as period_start,
    unioned.source,
    unioned.dated_by,
    unioned.sales,
    unioned.lower_quartile_price_gbp,
    unioned.median_price_gbp,
    unioned.mean_price_gbp,
    unioned.upper_quartile_price_gbp,
    unioned.is_complete_year,
    unioned.is_complete_year
        and unioned.year = max(if(unioned.is_complete_year, unioned.year, null)) over (partition by authorities.country)
        as is_latest_year,
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    concat(unioned.local_authority_code, '|', cast(unioned.year as string)) as council_house_price_id
from unioned
join {{ ref('dim_local_authority') }} authorities using (local_authority_code)
