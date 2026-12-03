-- Wholesale gas and electricity prices in Great Britain, monthly averages of day-ahead contracts, from Ofgem.
-- Ofgem writes these dates month first. Prices are also given in pence per kWh so the two fuels can share an axis:
-- electricity is quoted in pounds per MWh (divide by 10) and gas in pence per therm (a therm is 29.3071 kWh).
select
    date_trunc(parse_date('%m/%d/%Y', row_label), month) as month_start,
    if(chart_key = 'electricity_day_ahead_monthly', 'Electricity', 'Gas') as fuel,
    value as price,
    if(chart_key = 'electricity_day_ahead_monthly', '£/MWh', 'p/therm') as unit,
    if(chart_key = 'electricity_day_ahead_monthly', value / 10, value / 29.3071) as price_p_per_kwh
from {{ ref('stg_ofgem_wholesale_chart_values') }}
where chart_key in ('electricity_day_ahead_monthly', 'gas_day_ahead_monthly')
