{{ config(tags=['freshness']) }}
-- Councils count empty homes each October and the ministry publishes the count with the council
-- tax base by the next spring, so just before a release the newest count is about 560 days old.
-- Fails at 640 days, about eleven weeks late.
select max(count_date) as newest_count
from {{ ref('stg_vacant_dwellings') }}
having max(count_date) is null or date_diff(current_date(), max(count_date), day) > 640
