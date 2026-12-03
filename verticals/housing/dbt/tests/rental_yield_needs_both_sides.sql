-- Rental yield is twelve months' average rent over the standard-sales median price (the basis
-- that matches the ONS). It is empty where either side is missing or the median rests on fewer
-- than 10 standard sales, and otherwise equals that ratio, in the monthly roll-up and in the
-- local authority by year hub (whose inputs are worked out here from the facts).
with yields as (
    select
        'monthly' as roll_up,
        local_authority_code,
        format_date('%Y-%m', month) as period,
        average_rent_gbp,
        standard_sales_median_price_gbp,
        standard_sales_count,
        rental_yield
    from {{ ref('agg_local_authority_monthly') }}

    union all

    select
        'annual',
        hub.local_authority_code,
        cast(hub.year as string),
        rents.average_rent_gbp,
        medians.standard_sales_median_price_gbp,
        medians.standard_sales_count,
        hub.rental_yield
    from {{ ref('dim_local_authority_year') }} hub
    left join (
        select local_authority_code, extract(year from period_start) as year, avg(average_rent_gbp) as average_rent_gbp
        from {{ ref('fct_rents') }}
        where area_code_published = local_authority_code
        group by 1, 2
    ) rents using (local_authority_code, year)
    left join (
        select
            local_authority_code,
            extract(year from sale_date) as year,
            count(*) as standard_sales_count,
            any_value(median) as standard_sales_median_price_gbp
        from (
            select
                local_authority_code,
                sale_date,
                percentile_cont(price_gbp, 0.5) over (partition by local_authority_code, extract(year from sale_date)) as median
            from {{ ref('fct_sales') }}
            where has_geography and sale_category = 'Standard'
        )
        group by 1, 2
    ) medians using (local_authority_code, year)
)

select *
from yields
where if(
    average_rent_gbp is null or standard_sales_median_price_gbp is null or coalesce(standard_sales_count, 0) < 10,
    rental_yield is not null,
    rental_yield is null or abs(rental_yield - 12 * average_rent_gbp / standard_sales_median_price_gbp) > 1e-12
)
