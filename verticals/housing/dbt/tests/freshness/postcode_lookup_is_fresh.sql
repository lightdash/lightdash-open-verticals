{{ config(tags=['freshness']) }}
-- The lookup is quarterly and each edition includes postcodes introduced up to
-- its month. Fails if no postcode newer than 200 days exists.
select max(introduced_month) as newest_postcode_month
from {{ ref('dim_postcode') }}
having date_diff(current_date(), max(introduced_month), day) > 200
