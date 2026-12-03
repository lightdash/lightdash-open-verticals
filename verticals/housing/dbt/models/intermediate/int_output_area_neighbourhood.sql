-- One row per 2021 output area in England and Wales with the neighbourhood it sits in, from the
-- postcode lookup. Output areas nest within neighbourhoods, so every postcode in one carries the same
-- neighbourhood code (output_areas_have_one_neighbourhood checks it); the most common code is taken so
-- the model stays one row per output area even if that ever breaks.
select output_area_code, lsoa_code
from {{ ref('stg_postcodes') }}
where output_area_code is not null and lsoa_code is not null
group by output_area_code, lsoa_code
qualify row_number() over (partition by output_area_code order by count(*) desc, lsoa_code) = 1
