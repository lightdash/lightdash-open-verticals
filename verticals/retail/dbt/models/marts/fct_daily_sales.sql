-- One row per trading day of the gift retailer, December 2009 to December 2011. It did not trade on Saturdays.
with lines as (
    select
        lines.*,
        coalesce(customers.customer_type, 'No customer id') as customer_type
    from {{ ref('fct_order_lines') }} lines
    left join {{ ref('dim_customers') }} customers using (customer_id)
    where lines.is_sale or lines.is_cancelled_product
)

select
    invoice_date,
    customer_type,
    min(year) as year,
    cast(min(year) as string) as year_label,
    extract(month from invoice_date) as month_of_year,
    format_date('%B', invoice_date) as month_name,
    format_date('%A', invoice_date) as day_name,
    min(days_to_christmas) as days_to_christmas,
    {{ is_run_up('min(days_to_christmas)', 'min(year)') }} as is_run_up,
    {{ run_up_week('min(days_to_christmas)', 'min(year)') }} as run_up_week,
    count(distinct if(is_sale, invoice, null)) as orders,
    sum(if(is_sale, line_value_gbp, 0)) as revenue_gbp,
    sum(if(is_sale, quantity, 0)) as units,
    sum(if(is_sale and is_christmas_product, line_value_gbp, 0)) as christmas_product_revenue_gbp,
    sum(if(is_cancelled_product, -line_value_gbp, 0)) as cancelled_value_gbp
from lines
group by invoice_date, customer_type
