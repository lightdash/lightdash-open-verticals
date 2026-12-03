{{ config(tags=['freshness']) }}
-- Planning statistics are published quarterly, about twelve weeks after the quarter ends, so just
-- before a release the newest quarter began up to about 265 days ago. Fails at 300 days.
select max(period_start) as newest_quarter
from {{ ref('stg_planning_decisions_by_type') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 300
