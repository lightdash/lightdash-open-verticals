{{ config(tags=['freshness']) }}
-- Inside Airbnb publishes a new scrape of each city about every three months. Fails when any
-- city's newest scrape is more than 200 days old, which allows one skipped scrape.
select city, max(snapshot_date) as newest_scrape
from {{ ref('stg_inside_airbnb_listings') }}
group by city
having max(snapshot_date) is null or date_diff(current_date(), max(snapshot_date), day) > 200
