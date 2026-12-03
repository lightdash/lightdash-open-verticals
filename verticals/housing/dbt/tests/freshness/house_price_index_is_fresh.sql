{{ config(tags=['freshness']) }}
-- The index is published about seven weeks after the month it covers, so its
-- newest month can be up to 106 days old just before a release.
select max(month) as newest_month
from {{ ref('fct_house_price_index') }}
having date_diff(current_date(), max(month), day) > 130
