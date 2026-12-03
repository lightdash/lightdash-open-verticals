{{ config(tags=['freshness']) }}
-- Private rents are published monthly, about seven weeks after the month they cover, so just
-- before a release the newest month is up to about 80 days old. Fails at 110 days: a month late.
select max(period_start) as newest_month
from {{ ref('stg_ons_rents') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 110
