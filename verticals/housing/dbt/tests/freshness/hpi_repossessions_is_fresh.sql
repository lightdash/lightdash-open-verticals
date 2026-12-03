{{ config(tags=['freshness']) }}
-- Repossession sales come with the monthly UK House Price Index release, whose file runs about two
-- months behind its name, so just before a release the newest month is up to about 170 days old.
-- Fails at 200 days.
select max(period_start) as newest_month
from {{ ref('stg_hpi_repossessions') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 200
