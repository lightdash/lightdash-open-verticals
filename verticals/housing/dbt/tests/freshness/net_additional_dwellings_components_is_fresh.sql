{{ config(tags=['freshness']) }}
-- Net additional dwellings are published each November for the financial year that ended the
-- March before, so just before a release the newest year began about 970 days ago. Fails at 1,020
-- days, about seven weeks late.
select max(period_start) as newest_financial_year
from {{ ref('stg_net_additional_dwellings_components') }}
having max(period_start) is null or date_diff(current_date(), max(period_start), day) > 1020
