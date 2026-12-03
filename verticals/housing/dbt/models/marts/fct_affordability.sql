-- ONS house price to workplace earnings ratios, one row per area and price year (ending
-- September), the six published measures as columns. Prices, earnings and ratios are not
-- additive: nothing is summed or averaged; a row for an abolished authority has
-- is_predecessor_area true.
with placed as (
    {{ place_in_current_authority(ref('stg_ons_affordability')) }}
),

pivoted as (

select
    to_hex(md5(concat(period_label, '|', coalesce(area_code_published, ''), '|', area_name))) as affordability_id,
    area_code_published,
    area_name,
    area_level,
    local_authority_code,
    mapping_status,
    coalesce(mapping_status = 'mapped', false) as is_predecessor_area,
    period_start,
    period_type,
    period_label,
    max(if(measure = 'median_price', value, null)) as median_price_gbp,
    max(if(measure = 'median_earnings', value, null)) as median_earnings_gbp,
    max(if(measure = 'median_ratio', value, null)) as median_ratio,
    max(if(measure = 'lower_quartile_price', value, null)) as lower_quartile_price_gbp,
    max(if(measure = 'lower_quartile_earnings', value, null)) as lower_quartile_earnings_gbp,
    max(if(measure = 'lower_quartile_ratio', value, null)) as lower_quartile_ratio
-- each area, year and measure is one staged row, so max picks that value
from placed
group by 2, 3, 4, 5, 6, 7, 8, 9, 10
)

select
    *,
    period_start = max(period_start) over () as is_latest_year
from pivoted
