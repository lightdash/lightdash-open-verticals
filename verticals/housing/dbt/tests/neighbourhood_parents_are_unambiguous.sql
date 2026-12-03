{{ config(severity='warn') }}
-- Neighbourhoods whose postcodes sit in two or more local authorities or two or more police force
-- areas. The spine gives each neighbourhood the parent most of its postcodes carry, so a row here
-- means some postcodes in it point elsewhere. 2021 neighbourhoods nest within authorities and
-- force areas, so this should be empty.
select
    lsoa_code,
    count(distinct local_authority_code) as local_authorities,
    count(distinct police_force_area_code) as police_force_areas,
    string_agg(distinct local_authority_code) as local_authority_codes,
    string_agg(distinct police_force_area_code) as police_force_area_codes
from {{ ref('stg_postcodes') }}
group by 1
having count(distinct local_authority_code) > 1 or count(distinct police_force_area_code) > 1
