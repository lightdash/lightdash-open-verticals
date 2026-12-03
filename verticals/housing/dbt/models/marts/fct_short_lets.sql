-- Airbnb listings in London, Bristol, Greater Manchester and Edinburgh on the day of Inside
-- Airbnb's newest scrape of each city, one row per listing, placed in today's council and
-- neighbourhood by the nearest live postcode to its published point.
-- * is_active: reviewed at least once in the last 12 months, Inside Airbnb's own sign that a
--   listing is really let (many listings are dormant).
-- * is_in_city_area: the listing's council is one the city's scrape covers: London's 33 boroughs
--   (the London region), Greater Manchester's ten districts, Bristol or Edinburgh. A point moved
--   over the edge into a neighbouring council (a London listing placed in Surrey, say) is kept but
--   flagged, so council totals cover only councils the scrape covers in full.
-- * is_available_over_90_nights: open for booking on more than 90 of the next 365 days. In London a
--   whole home may be let for at most 90 nights a year without planning permission.
with listings as (
    select
        listings.*,
        place.local_authority_code,
        place.lsoa_code,
        place.data_zone_code,
        place.distance_to_nearest_postcode_m
    from {{ ref('stg_inside_airbnb_listings') }} listings
    left join {{ ref('int_short_let_place') }} place using (short_let_id)
),

city_councils as (
    select
        case
            when region_code = 'E12000007' then 'london'
            when local_authority_code between 'E08000001' and 'E08000010' then 'greater-manchester'
            when local_authority_code = 'E06000023' then 'bristol'
            when local_authority_code = 'S12000036' then 'edinburgh'
        end as city,
        local_authority_code
    from {{ ref('dim_local_authority') }}
    where region_code = 'E12000007'
        or local_authority_code between 'E08000001' and 'E08000010'
        or local_authority_code in ('E06000023', 'S12000036')
)

select
    listings.short_let_id,
    listings.city,
    listings.city_name,
    listings.snapshot_date,
    extract(year from listings.snapshot_date) as snapshot_year,
    listings.listing_id,
    listings.neighbourhood_published,
    listings.latitude,
    listings.longitude,
    listings.local_authority_code,
    listings.lsoa_code,
    listings.data_zone_code,
    listings.distance_to_nearest_postcode_m,
    city_councils.local_authority_code is not null as is_in_city_area,
    case
        when listings.local_authority_code is null then 'not_placed'
        when city_councils.local_authority_code is null then 'outside_city_area'
        else 'placed'
    end as placement_status,
    listings.room_type,
    listings.is_whole_home,
    listings.price_gbp,
    listings.minimum_nights,
    listings.number_of_reviews,
    listings.number_of_reviews_ltm,
    listings.reviews_per_month,
    listings.last_review,
    coalesce(listings.number_of_reviews_ltm, 0) > 0 as is_active,
    listings.availability_365,
    coalesce(listings.availability_365, 0) > 90 as is_available_over_90_nights,
    listings.host_listings_count,
    coalesce(listings.host_listings_count, 1) > 1 as is_multi_listing_host,
    listings.licence is not null as has_licence_number
from listings
left join city_councils
    on city_councils.city = listings.city
    and city_councils.local_authority_code = listings.local_authority_code
