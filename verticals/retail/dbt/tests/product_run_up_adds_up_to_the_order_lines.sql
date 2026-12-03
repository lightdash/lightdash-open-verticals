-- The weekly product table must hold the same Christmas product revenue as the order lines for the two run-ups,
-- and only weeks 1 to 14 of 2010 and 2011. A row here means a join counted a line twice or lost one.
with built as (
    select round(sum(revenue_gbp)) as revenue, countif(year not in (2010, 2011) or run_up_week not between 1 and 14) as stray
    from {{ ref('fct_product_run_up') }}
),

expected as (
    select round(sum(lines.line_value_gbp)) as revenue
    from {{ ref('fct_order_lines') }} lines
    inner join {{ ref('dim_products') }} products using (stock_code)
    where lines.is_sale and products.is_christmas_product
      and lines.year in (2010, 2011)
      and lines.invoice_date between date(lines.year, 9, 3) and date(lines.year, 12, 9)
)

select built.revenue as built_revenue, expected.revenue as expected_revenue, built.stray
from built cross join expected
where built.revenue != expected.revenue or built.stray > 0
