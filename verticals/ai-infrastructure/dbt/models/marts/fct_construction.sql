-- US private construction spending: one row per month and kind of building.
-- Kinds overlap (data centres are part of offices, which are part of all buildings), so filter to one kind or
-- compare kinds side by side; never add kinds together.
with construction as (
    select * from {{ ref('stg_census_construction') }}
),

newest as (
    select max(month) as newest_month from construction
)

select
    concat(cast(construction.month as string), '-', construction.category) as construction_id,
    construction.month,
    date_trunc(construction.month, quarter) as quarter,
    date_add(date_trunc(construction.month, quarter), interval 2 month) <= newest.newest_month as is_in_whole_quarter,
    extract(year from construction.month) as year,
    construction.month = newest.newest_month as is_latest_month,
    date_diff(newest.newest_month, construction.month, month) < 12 as is_latest_twelve_months,
    construction.category,
    coalesce(kinds.building, construction.category) as building,
    coalesce(kinds.is_ai_related, false) as is_ai_related,
    coalesce(kinds.sort_order, 100 + construction.category_order) as building_order,
    construction.value_usd,
    construction.annual_rate_usd,
    construction.release_status
from construction
left join {{ ref('construction_kinds') }} kinds using (category)
cross join newest
