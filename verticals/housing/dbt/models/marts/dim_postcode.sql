select
    postcode_key,
    postcode,
    postcode_district,
    output_area_code,
    lsoa_code,
    msoa_code,
    local_authority_code,
    region_code,
    country,
    latitude,
    longitude,
    terminated_month is null as is_live,
    introduced_month,
    terminated_month
from {{ ref('stg_postcodes') }}
