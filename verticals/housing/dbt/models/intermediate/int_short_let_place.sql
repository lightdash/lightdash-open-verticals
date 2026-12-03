{{ config(materialized='table') }}
-- One row per Inside Airbnb listing with its nearest live postcode, by straight-line distance from
-- the published point, and that postcode's council and neighbourhood (2021 LSOA in England and
-- Wales, 2022 data zone in Scotland). Airbnb moves each point up to about 150 metres to hide the
-- address, so neighbourhoods near a boundary can be wrong; councils are sound.
--
-- The search joins on cells of 0.005 degrees of latitude by 0.008 of longitude (about 550 by
-- 550 metres in these cities) and looks in the listing's own cell and the 8 around it, never a
-- cross join. Every listing is in a city, so its nearest postcode is always well inside that.
with listings as (
    select
        short_let_id,
        latitude,
        longitude,
        cast(floor(latitude / 0.005) as int64) as cell_lat,
        cast(floor(longitude / 0.008) as int64) as cell_lon
    from {{ ref('stg_inside_airbnb_listings') }}
    where latitude is not null and longitude is not null
),

points as (
    select
        postcode_key,
        country_code,
        local_authority_code,
        lsoa_code,
        latitude,
        longitude,
        cast(floor(latitude / 0.005) as int64) as cell_lat,
        cast(floor(longitude / 0.008) as int64) as cell_lon
    from {{ ref('stg_postcode_points') }}
    where is_live and latitude is not null and longitude is not null
),

nearest as (
    select
        listings.short_let_id,
        points.postcode_key,
        points.country_code,
        points.local_authority_code,
        points.lsoa_code,
        st_distance(st_geogpoint(listings.longitude, listings.latitude), st_geogpoint(points.longitude, points.latitude)) as distance_m
    from listings
    cross join unnest([-1, 0, 1]) as step_lat
    cross join unnest([-1, 0, 1]) as step_lon
    join points
        on points.cell_lat = listings.cell_lat + step_lat
        and points.cell_lon = listings.cell_lon + step_lon
    qualify row_number() over (partition by listings.short_let_id order by distance_m, points.postcode_key) = 1
)

select
    listings.short_let_id,
    nearest.postcode_key as nearest_postcode_key,
    nearest.distance_m as distance_to_nearest_postcode_m,
    nearest.country_code,
    nearest.local_authority_code,
    if(nearest.country_code in ('E92000001', 'W92000004'), nearest.lsoa_code, null) as lsoa_code,
    if(nearest.country_code = 'S92000003', nearest.lsoa_code, null) as data_zone_code
from listings
left join nearest using (short_let_id)
