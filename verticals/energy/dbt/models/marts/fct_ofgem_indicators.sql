-- Every Ofgem retail market indicator as published, including the charts with no model of their own
-- (bill breakdown, supply margins, switching time, switching rates and customer credit balances).
select
    chart_key,
    chart_title,
    row_order,
    row_label,
    series_order,
    series,
    value
from {{ ref('stg_ofgem_chart_values') }}
