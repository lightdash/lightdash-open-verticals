-- One row per stock code sold by the gift retailer, with the description it carried most recently.
with sales as (
    select * from {{ ref('fct_order_lines') }}
    where is_sale
),

named as (
    select stock_code, description
    from sales
    where description is not null
    qualify row_number() over (partition by stock_code order by invoice_at desc, line_id desc) = 1
),

months as (
    select stock_code, extract(month from invoice_date) as month_of_year, sum(line_value_gbp) as revenue_gbp
    from sales
    group by 1, 2
    qualify row_number() over (partition by stock_code order by revenue_gbp desc, month_of_year) = 1
)

select
    sales.stock_code,
    named.description,
    {{ is_christmas_product('named.description') }} as is_christmas_product,
    min(sales.invoice_date) as first_sold_date,
    max(sales.invoice_date) as last_sold_date,
    any_value(months.month_of_year) as peak_month_of_year,
    sum(sales.quantity) as units_sold,
    sum(sales.line_value_gbp) as revenue_gbp
from sales
left join named using (stock_code)
left join months using (stock_code)
group by sales.stock_code, named.description
