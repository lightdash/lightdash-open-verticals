-- Ministry of Justice possession claims, orders, warrants and repossessions, one row per current
-- authority, quarter, possession type and action. Counts are additive, so rows published for an
-- abolished authority are summed into today's authority. No type or action is a total of the
-- others, but the actions are stages of one case (a claim, then an order, a warrant, a
-- repossession), so add within one action, never across actions. Zero counts are absent rows, never
-- zeros. Rows that cannot be placed (the "Not Identified" placeholder code 1000, the six rows
-- with no code, and the split code) stay as published with no local_authority_code, so national
-- totals still add up.
with staged as (
    select
        area_code,
        area_name,
        area_level,
        period_start,
        period_type,
        period_label,
        -- plain words: Private_Landlord becomes Private landlord
        concat(substr(possession_type, 1, 1), lower(replace(substr(possession_type, 2), '_', ' '))) as possession_type,
        concat(substr(possession_action, 1, 1), lower(replace(substr(possession_action, 2), '_', ' '))) as possession_action,
        value
    from {{ ref('stg_moj_possessions') }}
),

placed as (
    {{ place_in_current_authority('staged') }}
),

summed as (
{{ sum_into_current_authority(
    'placed',
    keys=['period_start', 'period_type', 'period_label', 'possession_type', 'possession_action'],
    measures=['value']
) }}
)

-- possession_id is the key Lightdash uses to keep totals right when this fact is joined beside
-- another; quarters_published_in_year is how many quarters of the row's calendar year the
-- publisher has out, so a part-year can be left out
select
    *,
    to_hex(md5(concat(coalesce(period_label, ''), '|', coalesce(local_authority_code, ''), '|', coalesce(area_code_published, ''), '|', coalesce(area_name, ''), '|', coalesce(possession_type, ''), '|', coalesce(possession_action, '')))) as possession_id,
    count(distinct period_start) over (partition by extract(year from period_start)) as quarters_published_in_year
from summed
