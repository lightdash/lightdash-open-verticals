-- crimes_last_12_months is filled in only for a neighbourhood whose police force area published every one of
-- the newest 12 months, and then it is the crimes on its rows in fct_crime in those months (0 if none);
-- population_where_crime_published is the population on exactly those rows.
with crime_months as (
    select distinct month
    from {{ ref('int_police_force_coverage') }}
    qualify dense_rank() over (order by month desc) <= 12
),

coverage as (
    select forces.police_force_area_code, countif(forces.is_published) as months_published
    from {{ ref('int_police_force_coverage') }} forces
    join crime_months using (month)
    group by 1
),

crimes as (
    select crime.lsoa_code, sum(crime.crimes) as crimes
    from {{ ref('fct_crime') }} crime
    join crime_months using (month)
    where crime.lsoa_code is not null
    group by 1
)

select agg.lsoa_code, coverage.months_published, agg.crime_months_published_last_12, agg.crimes_last_12_months, crimes.crimes
from {{ ref('agg_neighbourhood') }} agg
join {{ ref('dim_neighbourhood') }} dim using (lsoa_code)
left join coverage using (police_force_area_code)
left join crimes using (lsoa_code)
where agg.crime_months_published_last_12 is distinct from coverage.months_published
   or (coverage.months_published < 12 and (agg.crimes_last_12_months is not null or agg.population_where_crime_published is not null))
   or (coverage.months_published = 12 and (
        agg.crimes_last_12_months is distinct from coalesce(crimes.crimes, 0)
        or agg.population_where_crime_published is distinct from agg.population))
