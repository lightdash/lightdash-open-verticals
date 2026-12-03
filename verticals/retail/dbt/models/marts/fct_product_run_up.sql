-- One row per Christmas product, season (2010 or 2011) and week of the run-up in which it sold. Week 1 starts on
-- 3 September and week 14 ends on 9 December. A week with no sales has no row.
with lines as (
    select
        stock_code,
        year,
        invoice,
        customer_id,
        quantity,
        line_value_gbp,
        {{ run_up_week('days_to_christmas', 'year') }} as run_up_week
    from {{ ref('fct_order_lines') }}
    where is_sale and {{ is_run_up('days_to_christmas', 'year') }}
),

-- The week each customer first bought each product in each season. Sales without a customer id are not counted.
first_weeks as (
    select stock_code, year, customer_id, min(run_up_week) as run_up_week
    from lines
    where customer_id is not null
    group by 1, 2, 3
),

first_buyers as (
    select stock_code, year, run_up_week, count(*) as first_time_buyers
    from first_weeks
    group by 1, 2, 3
),

weeks as (
    select
        stock_code,
        year,
        run_up_week,
        sum(quantity) as units,
        sum(line_value_gbp) as revenue_gbp,
        count(distinct invoice) as orders
    from lines
    group by 1, 2, 3
)

select
    concat(weeks.stock_code, '-', cast(weeks.year as string), '-', cast(weeks.run_up_week as string)) as product_week_id,
    weeks.stock_code,
    products.description,
    weeks.year,
    weeks.run_up_week,
    weeks.units,
    weeks.revenue_gbp,
    weeks.orders,
    coalesce(first_buyers.first_time_buyers, 0) as first_time_buyers
from weeks
inner join {{ ref('dim_products') }} products using (stock_code)
left join first_buyers using (stock_code, year, run_up_week)
where products.is_christmas_product
