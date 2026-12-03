-- Average council tax by area and financial year, England only, the four published measures as
-- columns. Bills are not additive: nothing is summed or averaged; a row for an abolished
-- authority has is_predecessor_area true. Police, fire, combined authority and county precepts
-- sit beside the billing authorities (publisher_area_level). One old district (Medina) has no
-- published class on its average per dwelling; that measure takes the level of the others.
-- Rows where all four measures are empty (the authority did not exist that year) are dropped.
with levels as (
    select
        *,
        coalesce(
            max(if(publisher_area_level is not null, area_level, null)) over (partition by area_code, area_name, period_label),
            area_level
        ) as area_level_of_row
    from {{ ref('stg_council_tax_levels') }}
),

staged as (
    select * except (area_level, area_level_of_row), area_level_of_row as area_level
    from levels
),

placed as (
    {{ place_in_current_authority('staged') }}
)

select
    area_code_published,
    area_name,
    -- today's name for an authority published under its current code (the names the local
    -- authority filter offers), the published name for every other row
    if(mapping_status = 'current', local_authority_name, area_name) as area_name_current,
    area_level,
    max(publisher_area_level) as publisher_area_level,
    local_authority_code,
    mapping_status,
    coalesce(mapping_status = 'mapped', false) as is_predecessor_area,
    period_start,
    period_type,
    period_label,
    max(if(measure = 'band_d_area', value, null)) as band_d_whole_area_gbp,
    max(if(measure = 'band_d_including_parish', value, null)) as band_d_including_parish_gbp,
    max(if(measure = 'band_d_excluding_parish', value, null)) as band_d_excluding_parish_gbp,
    max(if(measure = 'average_per_dwelling', value, null)) as average_per_dwelling_gbp,
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    to_hex(md5(concat(coalesce(period_label, ''), '|', coalesce(area_code_published, ''), '|', coalesce(area_name, '')))) as council_tax_level_id
-- each area, year and measure is one staged row, so max picks that value
from placed
group by area_code_published, area_name, area_name_current, area_level, local_authority_code, mapping_status, is_predecessor_area, period_start, period_type, period_label
having countif(value is not null) > 0
