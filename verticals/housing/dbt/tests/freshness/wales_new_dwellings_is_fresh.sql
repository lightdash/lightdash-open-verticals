{{ config(tags=['freshness']) }}
-- The Welsh Government publishes new house building quarterly, about three months after the
-- quarter ends (April to June 2026 came out on 24 September 2026). Fails at 270 days after the
-- newest quarter began, which allows one late release.
select max(period_start) as newest_quarter
from {{ ref('stg_wales_new_dwellings') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 270
