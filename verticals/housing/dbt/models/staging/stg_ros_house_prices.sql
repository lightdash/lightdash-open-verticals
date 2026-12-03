-- Registers of Scotland residential sales and prices, one row per area and calendar year (the
-- year of registration): the 32 council areas and Scotland. Prices are pounds; the mean keeps
-- its decimals.
select
    area_code,
    area_name,
    if(area_level = 'council', 'local_authority', area_level) as area_level,
    date(year, 1, 1) as period_start,
    year,
    cast(max(if(measure = 'sales', value, null)) as int64) as sales,
    max(if(measure = 'lower_quartile_price', value, null)) as lower_quartile_price_gbp,
    max(if(measure = 'median_price', value, null)) as median_price_gbp,
    max(if(measure = 'mean_price', value, null)) as mean_price_gbp,
    max(if(measure = 'upper_quartile_price', value, null)) as upper_quartile_price_gbp
from {{ source('raw', 'ros_house_prices') }}
group by 1, 2, 3, 4, 5
