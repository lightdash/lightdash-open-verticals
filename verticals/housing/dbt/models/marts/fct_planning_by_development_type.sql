-- Planning decisions by development type (PS2) in England, one row per current authority,
-- calendar quarter and development type, with the number of decisions and the number granted.
-- Counts are additive, so rows published for an abolished authority are summed into today's
-- authority. Sum one set of types only:
-- * grand_total, major_total, minor_total and other_total are the publisher's totals of the
--   specific types and are flagged is_total.
-- * The technical details consent and permission in principle types are also counted in the
--   ordinary types (is_also_in_other_types).
-- * The specific types add up to the totals only from 2000 Q1 (types_add_up_to_totals): use the
--   totals for earlier quarters.
-- development_type_label names each type in words (the development_type_label macro).
-- Rows that cannot be placed (old ministry codes, national parks, development corporations, and
-- the paired rows under the code "-" told apart by row_part) stay as published.
with staged as (
    select
        area_code,
        area_name,
        area_level,
        row_part,
        period_start,
        period_type,
        period_label,
        development_type,
        -- each area, quarter, type and measure is one staged row, so max picks that value
        max(if(measure = 'decisions', value, null)) as decisions,
        max(if(measure = 'granted', value, null)) as granted
    from {{ ref('stg_planning_decisions_by_type') }}
    group by 1, 2, 3, 4, 5, 6, 7, 8
),

placed as (
    {{ place_in_current_authority('staged') }}
),

summed as (
    {{ sum_into_current_authority(
        'placed',
        keys=['row_part', 'period_start', 'period_type', 'period_label', 'development_type'],
        measures=['decisions', 'granted']
    ) }}
)

select
    *,
    development_type in ('grand_total', 'major_total', 'minor_total', 'other_total') as is_total,
    development_type in ('major_technical_details_consent', 'minor_technical_details_consent', 'minor_permission_in_principle') as is_also_in_other_types,
    period_start >= '2000-01-01' as types_add_up_to_totals,
    {{ development_type_label('development_type') }} as development_type_label,
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    to_hex(md5(concat(coalesce(period_label, ''), '|', coalesce(area_code_published, ''), '|', coalesce(area_name, ''), '|', coalesce(cast(row_part as string), ''), '|', coalesce(development_type, '')))) as planning_decision_id,
    -- how many quarters of the row's calendar year the publisher has out, so a part-year can be left out
    count(distinct period_start) over (partition by extract(year from period_start)) as quarters_published_in_year
from summed
