-- A warning, not an error: one hole in RTE's feed should not stop the weekly refresh. Short days are already left out by is_complete_day.
{{ config(severity='warn') }}
-- A finished day has 48 half hours, or 46 on the day the clocks go forward. RTE leaves the odd half hour empty
-- (midnight on 1 January 2026, for one), so a day may be a little short. Fewer than 46 means a real hole in the data.
select local_date, count(*) as half_hours
from {{ ref('fct_fr_grid') }}
where local_date < (select max(local_date) from {{ ref('fct_fr_grid') }})
group by 1
having count(*) not between 46 and 50
