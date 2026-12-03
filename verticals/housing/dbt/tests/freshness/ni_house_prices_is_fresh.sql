{{ config(tags=['freshness']) }}
-- Land & Property Services publishes the year's council statistics once a year, in late summer of
-- the year after (2024 was published in August 2025). Fails at 1,250 days after the newest year
-- began (2024 fails in June 2027), after one missed release.
select max(period_start) as newest_year
from {{ ref('stg_ni_house_prices') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 1250
