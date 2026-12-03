-- Inside Airbnb's newest scrape of Airbnb listings in London, Bristol, Greater Manchester and
-- Edinburgh, one row per city and listing. Titles and host details are not loaded.
select
    concat(city, '|', listing_id) as short_let_id,
    city,
    case city
        when 'london' then 'London'
        when 'bristol' then 'Bristol'
        when 'greater-manchester' then 'Greater Manchester'
        when 'edinburgh' then 'Edinburgh'
        else initcap(replace(city, '-', ' '))
    end as city_name,
    snapshot_date,
    listing_id,
    neighbourhood as neighbourhood_published,
    latitude,
    longitude,
    room_type,
    room_type = 'Entire home/apt' as is_whole_home,
    price_gbp,
    minimum_nights,
    number_of_reviews,
    number_of_reviews_ltm,
    reviews_per_month,
    last_review,
    host_listings_count,
    availability_365,
    nullif(licence, '') as licence
from {{ source('raw', 'inside_airbnb_listings') }}
