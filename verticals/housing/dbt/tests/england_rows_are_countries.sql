-- Rows the loaders label `england` (house building, net additional dwellings, council
-- tax) must stage as country, and the code-less ones too, so England is never national.
select 'council_tax_levels' as model, area_level, count(*) as row_count
from {{ ref('stg_council_tax_levels') }}
where publisher_area_level = 'england' and area_level != 'country'
group by 1, 2
union all
select 'house_building', area_level, count(*)
from {{ ref('stg_house_building') }}
where area_name = 'England' and area_level not in ('country')
group by 1, 2
union all
select 'net_additional_dwellings', area_level, count(*)
from {{ ref('stg_net_additional_dwellings') }}
where area_name = 'England' and area_level != 'country'
group by 1, 2
union all
select 'net_additional_dwellings_components', area_level, count(*)
from {{ ref('stg_net_additional_dwellings_components') }}
where area_name = 'England' and area_level != 'country'
group by 1, 2
