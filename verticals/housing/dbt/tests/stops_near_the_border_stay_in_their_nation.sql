-- A stop whose nearest postcode is Scottish is never placed in an English or Welsh neighbourhood, and a placed
-- stop always sits in the neighbourhood of its nearest postcode, within 2 km.
select stops.atco_code, stops.placement_status, stops.nearest_postcode_country_code, stops.lsoa_code
from {{ ref('int_stop_neighbourhood') }} stops
where (stops.nearest_postcode_country_code = 'S92000003' and (stops.lsoa_code is not null or stops.placement_status = 'placed'))
   or (stops.placement_status = 'placed' and (
        stops.lsoa_code is null
        or stops.distance_to_nearest_postcode_m > 2000
        or stops.nearest_postcode_country_code not in ('E92000001', 'W92000004')))
   or (stops.placement_status != 'placed' and stops.lsoa_code is not null)
