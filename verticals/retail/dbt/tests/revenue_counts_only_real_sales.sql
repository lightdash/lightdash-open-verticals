-- Revenue must come only from products sold at a price: no cancellation invoices, no postage, fees or manual
-- adjustments, no zero prices, no negative quantities. The daily and order tables must add up to the same total
-- as the lines, so no join has counted a line twice or lost one.
with wrong_lines as (
    select 'a line counted as a sale that is not one' as problem, count(*) as found
    from {{ ref('fct_order_lines') }}
    where is_sale
      and (starts_with(invoice, 'C') or quantity <= 0 or unit_price_gbp <= 0
           or stock_code in ('POST', 'DOT', 'M', 'D', 'S', 'B', 'C2', 'BANK CHARGES', 'AMAZONFEE')
           or starts_with(stock_code, 'ADJUST') or starts_with(stock_code, 'TEST') or starts_with(stock_code, 'GIFT_'))
),

totals as (
    select
        (select round(sum(line_value_gbp)) from {{ ref('fct_order_lines') }} where is_sale) as from_lines,
        (select round(sum(revenue_gbp)) from {{ ref('fct_daily_sales') }}) as from_days,
        (select round(sum(order_value_gbp)) from {{ ref('fct_orders') }} where not is_cancellation) as from_orders
)

select problem, found from wrong_lines where found > 0
union all
select 'daily revenue differs from the lines', from_days - from_lines from totals where from_days != from_lines
union all
select 'order revenue differs from the lines', from_orders - from_lines from totals where from_orders != from_lines
