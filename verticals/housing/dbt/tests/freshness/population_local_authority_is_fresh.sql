{{ config(tags=['freshness']) }}
-- ONS publishes the mid-year estimates for local authorities once a year, mid-2025 in October 2026,
-- so just before a release the newest mid-year date is about 825 days old. Fails at 900 days.
select max(period_start) as newest_mid_year
from {{ ref('stg_population_local_authority') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 900
