-- Online retail sales in Great Britain by sector and month, not seasonally adjusted: the share of each sector's
-- sales made online, and the value of an average week's online sales.
with series as (
    select
        mapping.sector,
        mapping.sort_order as sector_order,
        mapping.measure,
        ons.month_start,
        ons.value
    from {{ ref('stg_ons_series_values') }} ons
    inner join {{ ref('ons_internet_series') }} mapping on mapping.cdid = ons.cdid
)

select
    sector,
    sector_order,
    month_start,
    extract(year from month_start) as year,
    extract(month from month_start) as month_of_year,
    format_date('%B', month_start) as month_name,
    max(if(measure = 'online_share', value / 100, null)) as online_share,
    max(if(measure = 'online_weekly_sales', value * 1000000, null)) as online_weekly_sales_gbp,
    month_start = max(month_start) over () as is_latest_month
from series
group by sector, sector_order, month_start
