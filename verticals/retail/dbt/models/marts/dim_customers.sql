-- One row per customer of the gift retailer who has an id and at least one sale.
with sales as (
    select * from {{ ref('fct_orders') }}
    where not is_cancellation and customer_id is not null
),

medians as (
    select distinct customer_id, percentile_cont(units, 0.5) over (partition by customer_id) as typical_order_units
    from sales
)

select
    sales.customer_id,
    any_value(sales.country) as country,
    min(sales.invoice_date) as first_order_date,
    max(sales.invoice_date) as last_order_date,
    count(*) as orders,
    sum(sales.order_value_gbp) as spend_gbp,
    any_value(medians.typical_order_units) as typical_order_units,
    if(any_value(medians.typical_order_units) >= 200, 'Bulk buyer', 'Smaller buyer') as customer_type,
    logical_and(sales.month_of_year >= 10) as is_christmas_only,
    countif(sales.year = 2010 and sales.month_of_year >= 10) > 0 as bought_for_christmas_2010,
    countif(sales.year = 2010 and sales.month_of_year >= 10) > 0
        and countif(sales.invoice_date < date '2010-10-01') = 0 as was_new_for_christmas_2010,
    countif(sales.year = 2011) > 0 as came_back_in_2011,
    countif(sales.year = 2011 and sales.month_of_year >= 10) > 0 as came_back_for_christmas_2011
from sales
inner join medians using (customer_id)
group by sales.customer_id
