-- The neighbourhood median price is given only where it rests on 10 or more standard sales in the window, and
-- the window is the 36 complete months before the two provisional ones: its sales add up to the standard sales
-- placed in a neighbourhood in exactly those months.
with window_months as (
    select distinct sale_month
    from {{ ref('fct_sales') }}
    where not is_provisional
    qualify dense_rank() over (order by sale_month desc) <= 36
),

window_sales as (
    select count(*) as sales
    from {{ ref('fct_sales') }} sales
    join window_months using (sale_month)
    where sales.sale_category = 'Standard'
      and sales.lsoa_code is not null
),

agg as (
    select sum(standard_sales_last_36_months) as sales from {{ ref('agg_neighbourhood') }}
)

select lsoa_code, standard_sales_last_36_months, median_price_last_36_months_gbp, 'median rule' as problem
from {{ ref('agg_neighbourhood') }}
where (standard_sales_last_36_months < 10) != (median_price_last_36_months_gbp is null)
   or standard_sales_last_36_months is null

union all

select null, agg.sales, null, 'window total differs from fct_sales'
from agg
cross join window_sales
cross join (select count(*) as months from window_months) window_length
where agg.sales != window_sales.sales
   or window_length.months != 36
