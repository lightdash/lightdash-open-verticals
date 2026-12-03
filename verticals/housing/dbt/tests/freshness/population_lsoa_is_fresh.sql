{{ config(tags=['freshness']) }}
-- ONS publishes the neighbourhood estimates once a year, later than the local authority ones (mid-2024
-- in November 2025, mid-2025 due in December 2026), so just before a release the newest mid-year date is
-- about 885 days old. Fails at 960 days.
select max(period_start) as newest_mid_year
from {{ ref('stg_population_lsoa') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 960
