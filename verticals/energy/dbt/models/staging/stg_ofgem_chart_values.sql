select
    chart_key,
    chart_title,
    row_order,
    row_label,
    series_order,
    series,
    value
from {{ source('raw', 'ofgem_chart_values') }}
