{{ config(tags=['freshness']) }}
-- The rent quartiles snapshot was first released in November 2026 and the ONS has announced no
-- cadence. If it turns out to be yearly, the newest month is about 15 months old just before the
-- next release, so this fails at 500 days, which allows for a yearly release a month late.
select max(period_start) as newest_month
from {{ ref('stg_ons_rent_quartiles') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 500
