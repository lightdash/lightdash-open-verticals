-- Every territorial force area has a coverage row for each of the archive's 36 months, and the window is
-- the months police_force_months covers.
with window_months as (
    select count(distinct month) as months, min(month) as first_month, max(month) as last_month
    from {{ ref('stg_police_force_months') }}
),

per_force as (
    select
        forces.police_force_area_code,
        count(coverage.month) as months,
        min(coverage.month) as first_month,
        max(coverage.month) as last_month
    from {{ ref('police_force_areas') }} forces
    left join {{ ref('int_police_force_coverage') }} coverage using (police_force_area_code)
    group by 1
)

select per_force.*, window_months.months as window_months
from per_force
cross join window_months
where window_months.months != 36
   or per_force.months != 36
   or per_force.first_month != window_months.first_month
   or per_force.last_month != window_months.last_month
