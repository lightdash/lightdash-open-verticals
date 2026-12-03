{{ config(materialized='table') }}
-- A table: the nearest-postcode search is the heaviest join in the project.
--
-- One row per active NaPTAN stop with its nearest postcode point by straight-line grid distance, and the 2021
-- neighbourhood of that postcode. Postcodes are kept for all of Great Britain, so a stop near the border whose
-- nearest postcode is Scottish is seen as Scottish and left unplaced rather than pulled into England.
--
-- The search joins on 1 km grid cells, never a cross join. Pass one looks in the stop's own cell and the 8 around
-- it; any postcode outside those 9 cells is at least 1 km away, so a nearest postcode found under 1 km is the true
-- nearest. A stop with nothing under 1 km gets pass two over the 5 by 5 block (any postcode outside it is at least
-- 2 km away), which settles everything within the 2 km limit. Ties go to the lower postcode.
with stops as (
    select
        atco_code,
        stop_type,
        easting,
        northing,
        div(easting, 1000) as cell_e,
        div(northing, 1000) as cell_n
    from {{ ref('stg_naptan_stops') }}
),

points as (
    select
        postcode_key,
        country_code,
        lsoa_code,
        easting,
        northing,
        div(easting, 1000) as cell_e,
        div(northing, 1000) as cell_n
    from {{ ref('stg_postcode_points') }}
),

near as (
    select
        stops.atco_code,
        points.postcode_key,
        points.country_code,
        points.lsoa_code,
        sqrt(pow(stops.easting - points.easting, 2) + pow(stops.northing - points.northing, 2)) as distance
    from stops
    cross join unnest([-1, 0, 1]) as step_e
    cross join unnest([-1, 0, 1]) as step_n
    join points
        on points.cell_e = stops.cell_e + step_e
        and points.cell_n = stops.cell_n + step_n
    where stops.easting is not null and stops.northing is not null
    qualify row_number() over (partition by stops.atco_code order by distance, points.postcode_key) = 1
),

far_stops as (
    select stops.*
    from stops
    left join near using (atco_code)
    where stops.easting is not null
      and stops.northing is not null
      and (near.atco_code is null or near.distance >= 1000)
),

far as (
    select
        far_stops.atco_code,
        points.postcode_key,
        points.country_code,
        points.lsoa_code,
        sqrt(pow(far_stops.easting - points.easting, 2) + pow(far_stops.northing - points.northing, 2)) as distance
    from far_stops
    cross join unnest([-2, -1, 0, 1, 2]) as step_e
    cross join unnest([-2, -1, 0, 1, 2]) as step_n
    join points
        on points.cell_e = far_stops.cell_e + step_e
        and points.cell_n = far_stops.cell_n + step_n
    qualify row_number() over (partition by far_stops.atco_code order by distance, points.postcode_key) = 1
),

nearest as (
    select * from near where distance < 1000
    union all
    select * from far where distance <= 2000
)

select
    stops.atco_code,
    stops.stop_type,
    stops.easting,
    stops.northing,
    nearest.postcode_key as nearest_postcode_key,
    nearest.country_code as nearest_postcode_country_code,
    nearest.distance as distance_to_nearest_postcode_m,
    if(nearest.country_code in ('E92000001', 'W92000004'), nearest.lsoa_code, null) as lsoa_code,
    case
        when stops.easting is null or stops.northing is null then 'no_grid_reference'
        when nearest.atco_code is null then 'nearest_postcode_over_2km'
        when nearest.country_code = 'S92000003' then 'nearest_postcode_in_scotland'
        else 'placed'
    end as placement_status
from stops
left join nearest using (atco_code)
