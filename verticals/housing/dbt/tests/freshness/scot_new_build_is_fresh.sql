{{ config(tags=['freshness']) }}
-- Scottish new build figures are republished on data.gov.scot about once a year: the August 2026
-- edition ends in 2024 Q4. Fails at 1,100 days after the newest quarter began (2024 Q4 fails in
-- October 2027), so a missed yearly release is caught.
select max(period_start) as newest_quarter
from {{ ref('stg_scot_new_build') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 1100
