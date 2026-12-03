-- No row counts as published for a force area and month with no street file: is_force_published is true
-- only where police_force_months lists the area's own force for that month.
select crime.police_force_area_code, crime.month, sum(crime.crimes) as crimes
from {{ ref('fct_crime') }} crime
left join {{ ref('police_force_areas') }} forces using (police_force_area_code)
left join {{ ref('stg_police_force_months') }} published
    on published.force_slug = forces.force_slug
    and published.month = crime.month
where crime.is_force_published
  and published.month is null
group by 1, 2
