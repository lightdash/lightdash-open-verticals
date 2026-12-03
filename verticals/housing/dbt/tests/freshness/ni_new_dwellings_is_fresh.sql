{{ config(tags=['freshness']) }}
-- The Department of Finance publishes new dwelling starts and completions quarterly, about two
-- months after the quarter ends, but the files were last updated in November 2025 (to Q3 2025).
-- Fails at 640 days after the newest quarter began (Q3 2025 fails in April 2027).
select max(period_start) as newest_quarter
from {{ ref('stg_ni_new_dwellings') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 640
