-- One row per invoice that holds at least one product: a sale, or a cancellation of an earlier sale.
with lines as (
    select * from {{ ref('fct_order_lines') }}
    where is_sale or is_cancelled_product
)

select
    invoice,
    min(invoice_at) as invoice_at,
    min(invoice_date) as invoice_date,
    min(year) as year,
    format_date('%B', min(invoice_date)) as month_name,
    extract(month from min(invoice_date)) as month_of_year,
    any_value(customer_id) as customer_id,
    any_value(country) as country,
    logical_or(is_cancellation) as is_cancellation,
    if(logical_or(is_cancellation), 'Cancellation', 'Sale') as order_type,
    count(*) as lines,
    sum(abs(quantity)) as units,
    sum(abs(line_value_gbp)) as order_value_gbp,
    sum(abs(quantity)) >= 200 as is_bulk_order,
    extract(month from min(invoice_date)) >= 10 as is_peak_season,
    if(extract(month from min(invoice_date)) >= 10, 'October to December', 'January to September') as time_of_year,
    min(days_to_christmas) as days_to_christmas,
    {{ is_run_up('min(days_to_christmas)', 'min(year)') }} as is_run_up,
    {{ run_up_week('min(days_to_christmas)', 'min(year)') }} as run_up_week
from lines
group by invoice
