-- Bank of England Bank Rate, one row per day the Bank published it (working days), as a
-- percentage. Not additive.
select
    observation_date as date,
    period_start,
    period_type,
    period_label,
    value as bank_rate
from {{ ref('stg_boe_rates') }}
where series_name = 'bank_rate'
