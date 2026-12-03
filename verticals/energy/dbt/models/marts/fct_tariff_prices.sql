-- Annual dual fuel bill for a typical domestic customer, by tariff group and month.
-- Rows in each chart are one per month with no gaps, so the month is counted from the chart's first row.
-- The publisher's own date is not used for later rows because one is mistyped (2027 for 2026).
with first_month as (
    select chart_key, date_trunc(parse_date('%m/%d/%Y', row_label), month) as first_month
    from {{ ref('stg_ofgem_chart_values') }}
    where chart_key in ('retail_prices', 'cheapest_tariffs', 'prepayment_prices') and row_order = 1
    group by 1, 2
)

select
    date_add(first_month.first_month, interval chart.row_order - 1 month) as month_start,
    case chart.chart_key
        when 'retail_prices' then 'All payment methods'
        when 'cheapest_tariffs' then 'Cheapest by payment method'
        else 'Prepayment'
    end as price_group,
    chart.series as tariff,
    chart.value as annual_bill
from {{ ref('stg_ofgem_chart_values') }} chart
join first_month using (chart_key)
