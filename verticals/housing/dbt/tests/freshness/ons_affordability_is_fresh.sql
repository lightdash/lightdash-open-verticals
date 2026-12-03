{{ config(tags=['freshness']) }}
-- Affordability ratios are published each March for the year to the previous September, so just
-- before a release the newest year ended about 18 months (540 days) ago. Fails at 600 days.
select date_sub(date_add(max(period_start), interval 1 year), interval 1 day) as newest_year_end
from {{ ref('stg_ons_affordability') }}
having max(period_start) is null
    or date_diff(current_date(), date_sub(date_add(max(period_start), interval 1 year), interval 1 day), day) > 600
