-- Land & Property Services house price statistics for Northern Ireland's eleven councils, one row
-- per council and calendar year of sale, from 2005.
select
    area_code,
    area_name,
    'local_authority' as area_level,
    date(year, 1, 1) as period_start,
    year,
    sales,
    min_price as min_price_gbp,
    lower_quartile_price as lower_quartile_price_gbp,
    median_price as median_price_gbp,
    mean_price as mean_price_gbp,
    upper_quartile_price as upper_quartile_price_gbp,
    max_price as max_price_gbp
from {{ source('raw', 'ni_house_prices') }}
