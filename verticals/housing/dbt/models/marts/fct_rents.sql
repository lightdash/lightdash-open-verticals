-- ONS private rental prices, one row per area and month, as published. Rents and indices are
-- not additive: nothing is summed or averaged. A row for an abolished authority keeps its
-- published code, gets today's authority in local_authority_code and has is_predecessor_area
-- true. Northern Ireland areas have no code and are not placed.
with placed as (
    {{ place_in_current_authority(ref('stg_ons_rents')) }}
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
    {% for staged, fact in rent_columns().items() -%}
    {{ staged }} as {{ fact }},
    {% endfor -%}
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    to_hex(md5(concat(coalesce(cast(period_start as string), ''), '|', coalesce(area_code_published, ''), '|', coalesce(area_name, '')))) as rent_id
from placed
