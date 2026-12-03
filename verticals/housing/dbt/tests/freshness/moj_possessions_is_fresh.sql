{{ config(tags=['freshness']) }}
-- Possession statistics are published quarterly, about six weeks after the quarter ends, so just
-- before a release the newest quarter began up to about 230 days ago. Fails at 260 days.
select max(period_start) as newest_quarter
from {{ ref('stg_moj_possessions') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 260
