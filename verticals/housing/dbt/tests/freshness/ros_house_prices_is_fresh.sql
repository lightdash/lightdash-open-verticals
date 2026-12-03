{{ config(tags=['freshness']) }}
-- Registers of Scotland's council figures are republished on data.gov.scot about once a year, and
-- run well behind: the September 2026 edition ends in 2023. Fails when the newest year began more
-- than five years ago (2023 fails in January 2028), so one missed yearly release is caught.
select max(period_start) as newest_year
from {{ ref('stg_ros_house_prices') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 1825
