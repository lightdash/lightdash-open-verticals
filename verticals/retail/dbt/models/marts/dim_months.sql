-- One row per month from January 1988, when the CPI series start, to the newest month any spending source reaches.
-- Months after the newest CPI release carry its value forward, flagged, so the newest spending can still be priced.
with bounds as (
    select greatest(
        (select max(month_start) from {{ ref('stg_cpi_values') }}),
        (select date_trunc(max(spend_date), month) from {{ ref('stg_revolut_spending_values') }}),
        (select max(month_start) from {{ ref('fct_retail_sales') }})
    ) as last_month
),

months as (
    select month_start
    from bounds, unnest(generate_date_array(date '1988-01-01', bounds.last_month, interval 1 month)) as month_start
),

cpi as (
    select
        month_start,
        max(if(cdid = 'D7BT', value, null)) as cpi_all_items,
        max(if(cdid = 'D7BU', value, null)) as cpi_food,
        max(if(cdid = 'D7BW', value, null)) as cpi_clothing,
        max(if(cdid = 'D7BY', value, null)) as cpi_household_goods
    from {{ ref('stg_cpi_values') }}
    group by 1
),

latest as (
    select month_start as latest_cpi_month, cpi_all_items as latest_cpi
    from cpi
    where cpi_all_items is not null
    qualify row_number() over (order by month_start desc) = 1
),

filled as (
    select
        m.month_start,
        c.cpi_all_items,
        c.cpi_food,
        c.cpi_clothing,
        c.cpi_household_goods,
        c.cpi_all_items is not null as is_cpi_published,
        last_value(c.cpi_all_items ignore nulls) over (order by m.month_start) as cpi_all_items_carried,
        l.latest_cpi_month,
        l.latest_cpi
    from months m
    left join cpi c using (month_start)
    cross join latest l
)

select
    month_start,
    extract(year from month_start) as year,
    format_date('%B', month_start) as month_name,
    cpi_all_items,
    cpi_food,
    cpi_clothing,
    cpi_household_goods,
    is_cpi_published,
    latest_cpi_month,
    safe_divide(cpi_all_items, lag(cpi_all_items, 12) over (order by month_start)) - 1 as price_rise_on_the_year,
    -- Multiply a month's pounds by this to state them in the prices of the newest CPI month.
    safe_divide(latest_cpi, cpi_all_items_carried) as to_latest_prices
from filled
