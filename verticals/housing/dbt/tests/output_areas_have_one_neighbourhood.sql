-- Output areas nest within neighbourhoods: every postcode in an output area must carry the same
-- neighbourhood code, so int_output_area_neighbourhood can give each output area one neighbourhood.
-- Returns each output area whose postcodes carry two or more.
select
    output_area_code,
    count(distinct lsoa_code) as neighbourhoods,
    string_agg(distinct lsoa_code) as lsoa_codes
from {{ ref('stg_postcodes') }}
group by 1
having count(distinct lsoa_code) > 1
