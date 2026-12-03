-- A sale that resolves to an area must also get its postcode district's centre,
-- or it would vanish from the district map.
select sale_id
from {{ ref('int_sale_geography') }}
where has_geography and latitude is not null
  and (postcode_district_latitude is null or postcode_district_longitude is null)
limit 10
