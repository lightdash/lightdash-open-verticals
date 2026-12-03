-- Empty homes in England, one row per area and October count since 2004: every empty home on
-- the council tax list, those empty for more than six months, and the difference (empty for
-- six months or less). Counts are additive, so rows published for an abolished authority are
-- summed into today's authority. England and the regions stay as published: sum one
-- area_level at a time. Councils count on the first Monday in October (1 November in 2004).
with by_area as (
    select
        area_code,
        area_name,
        area_level,
        period_start,
        period_type,
        period_label,
        any_value(count_date) as count_date,
        max(if(measure = 'all_vacant', value, null)) as empty_homes,
        max(if(measure = 'long_term_vacant', value, null)) as long_term_empty_homes
    from {{ ref('stg_vacant_dwellings') }}
    group by area_code, area_name, area_level, period_start, period_type, period_label
),

placed as (
    {{ place_in_current_authority('by_area') }}
),

summed as (
    {{ sum_into_current_authority(
        'placed',
        keys=['period_start', 'period_type', 'period_label', 'count_date'],
        measures=['empty_homes', 'long_term_empty_homes']
    ) }}
)

select
    to_hex(md5(concat(period_label, '|', coalesce(area_code_published, ''), '|', area_name))) as empty_homes_id,
    *,
    empty_homes - long_term_empty_homes as short_term_empty_homes,
    period_start = (select max(period_start) from by_area) as is_latest_count
from summed
