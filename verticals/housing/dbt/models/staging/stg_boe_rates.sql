-- Bank of England Bank Rate (daily) and mortgage rates (monthly, stamped at month
-- end). UK-wide, so every row is the United Kingdom at level national. A daily series has period_type day and its period_start is the
-- date; a monthly series starts on the first of its month.
select
    if(series_name = 'bank_rate', date, date_trunc(date, month)) as period_start,
    if(series_name = 'bank_rate', 'day', 'month') as period_type,
    date as observation_date,
    cast(date as string) as period_label,
    series_code,
    series_name,
    'K02000001' as area_code,
    'United Kingdom' as area_name,
    'national' as area_level,
    safe_cast(value as float64) as value
from {{ source('raw', 'boe_rates') }}
