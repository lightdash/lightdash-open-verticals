-- ONS Annual Survey of Hours and Earnings, gross annual pay, one row per area and calendar year.
-- Pay is not additive: nothing is summed or averaged; a row for an abolished authority has
-- is_predecessor_area true. Years before 2012 use old three-digit council codes, which cannot
-- be placed (mapping_status unmapped). The newest year is provisional.
with placed as (
    {{ place_in_current_authority(ref('stg_ashe_earnings')) }}
)

select
    area_code_published,
    area_name,
    area_level,
    local_authority_code,
    mapping_status,
    coalesce(mapping_status = 'mapped', false) as is_predecessor_area,
    period_start,
    period_type,
    period_label,
    is_provisional,
    max(if(measure = 'median', value, null)) as median_annual_pay_gbp,
    max(if(measure = 'lower_quartile', value, null)) as lower_quartile_annual_pay_gbp,
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    to_hex(md5(concat(coalesce(period_label, ''), '|', coalesce(area_code_published, ''), '|', coalesce(area_name, '')))) as earnings_id
-- each area, year and measure is one staged row, so max picks that value
from placed
group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
