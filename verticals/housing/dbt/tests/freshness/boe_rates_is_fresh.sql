{{ config(tags=['freshness']) }}
-- The Bank of England publishes Bank Rate every working day and the mortgage rates monthly, early
-- in the month after (stamped with the month's last day). Loads are weekly, so Bank Rate fails at
-- 14 days and each mortgage series at 75 days, a month late. One row per stale series.
select series_name, max(observation_date) as newest_date
from {{ ref('stg_boe_rates') }}
group by series_name
having max(observation_date) is null
    or date_diff(current_date(), max(observation_date), day) > if(series_name = 'bank_rate', 14, 75)
