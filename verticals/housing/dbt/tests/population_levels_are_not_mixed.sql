-- Neighbourhood rows (and only they) carry a neighbourhood code and come from the neighbourhood estimates,
-- and every area keeps one level in every year, so a filter on one level never mixes levels.
select 'neighbourhood code on another level, or missing' as problem, area_code_published, area_level, count(*) as row_count
from {{ ref('fct_population') }}
where (area_level = 'neighbourhood') != (lsoa_code is not null)
   or (lsoa_code is not null and lsoa_code != area_code_published)
group by 2, 3

union all

select 'more than one level', area_code_published, string_agg(distinct area_level), count(*)
from {{ ref('fct_population') }}
group by 2
having count(distinct area_level) > 1

union all

select 'neighbourhood row not in the neighbourhood estimates', fact.area_code_published, fact.area_level, count(*)
from {{ ref('fct_population') }} fact
left join {{ ref('stg_population_lsoa') }} staged
    on staged.lsoa_code = fact.area_code_published and staged.period_start = fact.period_start
where fact.area_level = 'neighbourhood' and staged.lsoa_code is null
group by 2, 3
