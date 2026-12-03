-- The one place a sale's postcode is turned into area codes. Everything
-- downstream joins on these codes, never on address text. Sales whose
-- postcode is missing or unknown are kept, with no geography.
with district_centres as (
    -- the middle of each postcode district (the "AL1" in "AL1 3JE"), for maps
    select
        postcode_district,
        avg(latitude) as postcode_district_latitude,
        avg(longitude) as postcode_district_longitude
    from {{ ref('stg_postcodes') }}
    where latitude is not null
    group by 1
)

select
    sales.sale_id,
    sales.postcode_key,
    postcodes.postcode_district,
    postcodes.output_area_code,
    postcodes.lsoa_code,
    postcodes.msoa_code,
    postcodes.local_authority_code,
    postcodes.region_code,
    postcodes.country,
    postcodes.latitude,
    postcodes.longitude,
    district_centres.postcode_district_latitude,
    district_centres.postcode_district_longitude,
    postcodes.postcode_key is not null as has_geography
from {{ ref('stg_price_paid') }} sales
left join {{ ref('stg_postcodes') }} postcodes using (postcode_key)
left join district_centres using (postcode_district)
