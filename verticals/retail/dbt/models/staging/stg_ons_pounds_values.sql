select
    sheet,
    sector as published_sector,
    sector_code,
    month_label,
    month_start,
    weeks,
    value_thousands * 1000 as weekly_sales_gbp
from {{ source('raw', 'ons_pounds_values') }}
