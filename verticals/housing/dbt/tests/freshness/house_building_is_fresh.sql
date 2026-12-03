{{ config(tags=['freshness']) }}
-- House building is published quarterly, about twelve weeks after the quarter ends, so just
-- before a release the newest quarter began up to about 265 days ago. Fails at 300 days. Only the
-- quarterly table is checked: the annual one moves once a year.
select max(period_start) as newest_quarter
from {{ ref('stg_house_building') }}
where period_type = 'quarter'
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 300
