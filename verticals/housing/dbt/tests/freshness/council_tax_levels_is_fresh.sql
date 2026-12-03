{{ config(tags=['freshness']) }}
-- Council tax levels are published each March for the financial year starting in April, so just
-- before a release the newest year began about 360 days ago. Fails at 420 days, two months late.
select max(period_start) as newest_financial_year
from {{ ref('stg_council_tax_levels') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 420
