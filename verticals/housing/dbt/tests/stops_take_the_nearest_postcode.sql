-- The grid-cell search finds the true nearest postcode: for a sample of about one active stop in 2,000, the
-- nearest postcode within 2 km by brute force over every postcode point is at the same distance as the one
-- int_stop_neighbourhood took, and a stop with none within 2 km is unplaced for that reason.
with sample as (
    select atco_code, easting, northing
    from {{ ref('stg_naptan_stops') }}
    where easting is not null and mod(abs(farm_fingerprint(atco_code)), 2000) = 0
),

nearest as (
    select
        sample.atco_code,
        min(sqrt(pow(sample.easting - points.easting, 2) + pow(sample.northing - points.northing, 2))) as distance
    from sample
    join {{ ref('stg_postcode_points') }} points
        on points.easting between sample.easting - 2000 and sample.easting + 2000
        and points.northing between sample.northing - 2000 and sample.northing + 2000
    group by 1
)

select sample.atco_code, nearest.distance, stops.distance_to_nearest_postcode_m, stops.placement_status
from sample
left join nearest using (atco_code)
left join {{ ref('int_stop_neighbourhood') }} stops using (atco_code)
where stops.atco_code is null
   or (nearest.distance is null or nearest.distance > 2000) != (stops.placement_status = 'nearest_postcode_over_2km')
   or (nearest.distance <= 2000 and abs(nearest.distance - stops.distance_to_nearest_postcode_m) > 1e-6)
