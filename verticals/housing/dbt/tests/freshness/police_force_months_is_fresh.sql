{{ config(tags=['freshness']) }}
-- data.police.uk publishes a new archive each month, about five weeks after the month it ends on,
-- and the newest month is dated its first day, so just before a release it is about 95 to 100 days old
-- (89 days on 29 November 2026 with the publisher on time). Fails at 120 days.
select max(period_start) as newest_month
from {{ ref('stg_police_force_months') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 120
