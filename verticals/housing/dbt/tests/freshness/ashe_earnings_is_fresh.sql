{{ config(tags=['freshness']) }}
-- Earnings are published each October or November for that year (provisional), so just before a
-- release the newest year began about 22 months (690 days) ago. Fails at 760 days, two months late.
select max(period_start) as newest_year
from {{ ref('stg_ashe_earnings') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 760
