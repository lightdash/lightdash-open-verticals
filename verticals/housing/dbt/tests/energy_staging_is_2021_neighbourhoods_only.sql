-- Staged energy rows are on the 2021 neighbourhoods only: years from 2015, no Unallocated rows and
-- no Scottish data zones. Returns any row outside the spine or before 2015, and any fuel and year
-- that does not hold all 35,672 neighbourhoods.
with outside as (
    select energy.fuel, energy.year, energy.lsoa_code, 'not a 2021 neighbourhood' as problem
    from {{ ref('stg_energy_consumption_lsoa') }} energy
    left join {{ ref('int_neighbourhood_spine') }} spine using (lsoa_code)
    where spine.lsoa_code is null

    union all

    select fuel, year, lsoa_code, 'year before 2015'
    from {{ ref('stg_energy_consumption_lsoa') }}
    where year < 2015
),

year_counts as (
    select fuel, year, count(distinct lsoa_code) as neighbourhoods
    from {{ ref('stg_energy_consumption_lsoa') }}
    group by 1, 2
),

short_years as (
    select fuel, year, cast(null as string) as lsoa_code, concat(cast(neighbourhoods as string), ' neighbourhoods') as problem
    from year_counts
    where neighbourhoods != 35672
)

select * from outside
union all
select * from short_years
