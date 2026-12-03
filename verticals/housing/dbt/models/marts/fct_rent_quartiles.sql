-- ONS rent quartiles by bedroom count, one row per area and month, as published. A 12-month
-- snapshot: the publisher says its months are not comparable with each other, so never chart
-- them as a trend (is_snapshot_not_trend). Not additive: nothing is summed or averaged; a row
-- for an abolished authority has is_predecessor_area true.
with placed as (
    {{ place_in_current_authority(ref('stg_ons_rent_quartiles')) }}
)

select
    area_code_published,
    area_name,
    area_level,
    local_authority_code,
    mapping_status,
    coalesce(mapping_status = 'mapped', false) as is_predecessor_area,
    region_or_country_name,
    period_start,
    period_type,
    period_label,
    true as is_snapshot_not_trend,
    {% for staged, fact in rent_quartile_columns().items() -%}
    {{ staged }} as {{ fact }}{% if not loop.last %},{% endif %}
    {% endfor %}
from placed
