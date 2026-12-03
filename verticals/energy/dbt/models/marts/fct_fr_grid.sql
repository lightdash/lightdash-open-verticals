{{ config(partition_by={'field': 'local_date', 'data_type': 'date', 'granularity': 'month'}) }}
-- France's electricity system every half hour: demand, generation by source, trade and CO2 intensity.
with half_hours as (
    select
        ts as half_hour_utc,
        date(ts, 'Europe/Paris') as local_date,
        format_timestamp('%H:%M', ts, 'Europe/Paris') as local_time,
        extract(hour from datetime(ts, 'Europe/Paris')) + extract(minute from datetime(ts, 'Europe/Paris')) / 60 as local_hour,
        is_consolidated,
        demand_mw,
        forecast_d1_mw as forecast_mw,
        nuclear_mw, wind_mw, solar_mw, hydro_mw, gas_mw, coal_mw, oil_mw, bioenergy_mw,
        pumping_mw,
        physical_exchange_mw as net_import_mw,
        co2_g_per_kwh,
        ifnull(nuclear_mw, 0) + ifnull(wind_mw, 0) + ifnull(solar_mw, 0) + ifnull(hydro_mw, 0) + ifnull(gas_mw, 0)
            + ifnull(coal_mw, 0) + ifnull(oil_mw, 0) + ifnull(bioenergy_mw, 0) as production_mw,
        ifnull(nuclear_mw, 0) + ifnull(wind_mw, 0) + ifnull(solar_mw, 0) + ifnull(hydro_mw, 0)
            + ifnull(bioenergy_mw, 0) as low_carbon_mw
    from {{ ref('stg_rte_eco2mix_national') }}
),

numbered as (
    select *,
        -- Half hours elapsed since midnight in France, so a half hour RTE did not publish leaves a gap instead of shifting the rest.
        div(timestamp_diff(half_hour_utc, timestamp(local_date, 'Europe/Paris'), minute), 30) as slot,
        count(*) over (partition by local_date) as slots_in_day
    from half_hours
)

-- The newest day in the data is today, still filling, however many half hours it has so far.
select * except (slots_in_day, is_whole),
    is_whole as is_complete_day,
    local_date = max(if(is_whole, local_date, null)) over () as is_latest_day
from (
    select *, slots_in_day >= 46 and local_date < max(local_date) over () as is_whole
    from numbered
)
