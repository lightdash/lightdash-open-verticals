-- Housing supply in England, one row per current authority and financial year. Counts are
-- additive, so rows published for an abolished authority are summed into today's authority.
--
-- net_additional_dwellings is table 122, the primary measure of housing supply, from 2001-02.
-- The main flows come from table 123 and start in 2012-13 (earlier years have the net figure
-- only): new_build_completions + net_conversions + net_change_of_use +
-- net_other_gains_and_losses - demolitions (+ adjustment_to_census_2021, to 2020-21) gives the
-- net figure. demolitions is a positive count that is subtracted.
--
-- The pdr_, new_build_pdr_ and demolitions_pdr columns are "of which" splits for permitted
-- development: parts of the main flows above, never to be added to them or to each other's
-- totals (pdr_total_to_residential and new_build_pdr_total are themselves totals of their
-- group).
--
-- The two tables name some areas differently ("Wiltshire" and "Wiltshire UA"), so their rows
-- are matched on code, or on name where there is no code, and table 122's name is kept. In
-- 2012-13 the two tables put a few authorities under different codes (one under a code that
-- splits, so it cannot be placed), so flows and net differ for those authorities in that year
-- only. Counties, England and group rows stay as published: sum one area_level at a time.
{%- set components = housing_supply_flows() + housing_supply_permitted_development() %}
with published as (
    select
        area_code, publisher_code, area_name, area_level, period_start, period_type, period_label,
        true as is_table_122,
        'net_additional_dwellings' as measure,
        net_additional_dwellings as value
    from {{ ref('stg_net_additional_dwellings') }}

    union all

    select
        area_code, publisher_code, area_name, area_level, period_start, period_type, period_label,
        false,
        component,
        value
    from {{ ref('stg_net_additional_dwellings_components') }}
    -- table 122 is the net figure; table 123's own net_additions equals it
    where component != 'net_additions'
),

by_area as (
    select
        any_value(area_code) as area_code,
        array_agg(publisher_code ignore nulls order by is_table_122 desc limit 1)[safe_offset(0)] as publisher_code,
        array_agg(area_name order by is_table_122 desc limit 1)[offset(0)] as area_name,
        area_level,
        period_start,
        period_type,
        period_label,
        -- each area, year and measure is one published row, so max picks that value
        max(if(measure = 'net_additional_dwellings', value, null)) as net_additional_dwellings,
        {% for c in components -%}
        max(if(measure = '{{ c }}', value, null)) as {{ c }}{% if not loop.last %},{% endif %}
        {% endfor %}
    from published
    group by coalesce(area_code, area_name), area_level, period_start, period_type, period_label
),

placed as (
    {{ place_in_current_authority('by_area') }}
),

summed as (
{{ sum_into_current_authority(
    'placed',
    keys=['period_start', 'period_type', 'period_label'],
    measures=['net_additional_dwellings'] + components,
    published=['area_code_published', 'publisher_code']
) }}
)

-- the key Lightdash uses to keep totals right when this fact is joined beside another
select
    *,
    to_hex(md5(concat(coalesce(period_label, ''), '|', coalesce(area_level, ''), '|', coalesce(area_code_published, ''), '|', coalesce(area_name, '')))) as housing_supply_id
from summed
