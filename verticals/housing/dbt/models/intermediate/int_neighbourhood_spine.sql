{{ config(materialized='table') }}
-- A table, not a view: every neighbourhood check and dim_neighbourhood reads it, and it scans the
-- postcode lookup.
--
-- One row per 2021 neighbourhood (LSOA) in England and Wales: the 35,672 codes in the ONS names list
-- (33,755 E01, 1,917 W01). Each parent (wider neighbourhood, local authority, region, country, police
-- force area) is the one most of the neighbourhood's postcodes carry, live or terminated, ties broken by
-- the lower code; 2021 neighbourhoods nest within all of them, and neighbourhood_parents_are_unambiguous
-- warns if a postcode ever points elsewhere. The centre point is the mean latitude and longitude of the
-- neighbourhood's live postcodes, empty if it has none with a position.
{%- set parents = ['msoa_code', 'local_authority_code', 'region_code', 'country', 'police_force_area_code'] %}
with names as (
    select area_code as lsoa_code, area_name as lsoa_name
    from {{ ref('stg_neighbourhood_names') }}
    where area_level = 'LSOA'
),

postcodes as (
    select lsoa_code, {{ parents | join(', ') }}, terminated_month, latitude, longitude
    from {{ ref('stg_postcodes') }}
),
{% for parent in parents %}
{{ parent }}_mode as (
    select lsoa_code, {{ parent }}
    from postcodes
    where {{ parent }} is not null
    group by lsoa_code, {{ parent }}
    qualify row_number() over (partition by lsoa_code order by count(*) desc, {{ parent }}) = 1
),
{% endfor %}
centres as (
    select lsoa_code, avg(latitude) as latitude, avg(longitude) as longitude
    from postcodes
    where terminated_month is null
      and latitude is not null
    group by 1
)

select
    names.lsoa_code,
    names.lsoa_name,
    msoa_code_mode.msoa_code,
    msoa_names.area_name as msoa_name,
    local_authority_code_mode.local_authority_code,
    region_code_mode.region_code,
    country_mode.country,
    police_force_area_code_mode.police_force_area_code,
    centres.latitude,
    centres.longitude
from names
left join msoa_code_mode using (lsoa_code)
left join local_authority_code_mode using (lsoa_code)
left join region_code_mode using (lsoa_code)
left join country_mode using (lsoa_code)
left join police_force_area_code_mode using (lsoa_code)
left join centres using (lsoa_code)
left join {{ ref('stg_neighbourhood_names') }} msoa_names
    on msoa_names.area_code = msoa_code_mode.msoa_code
    and msoa_names.area_level = 'MSOA'
