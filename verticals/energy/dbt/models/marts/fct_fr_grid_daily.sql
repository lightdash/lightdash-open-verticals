{{ config(partition_by={'field': 'local_date', 'data_type': 'date', 'granularity': 'month'}, cluster_by=['region_code']) }}
-- One row per day for France and for each region: totals, the mix, the CO2 range and the cleanest four hours to use power.
with half_hours as (
    select
        'FR' as region_code, 'France' as region_name, local_date, slot, local_time, local_hour, is_complete_day, is_latest_day,
        demand_mw, production_mw, nuclear_mw, wind_mw, solar_mw, hydro_mw,
        net_import_mw as net_inflow_mw,
        cast(co2_g_per_kwh as float64) as co2
    from {{ ref('fct_fr_grid') }}
    union all
    select
        region_code, region_name, local_date, slot, local_time, local_hour, is_complete_day, is_latest_day,
        demand_mw, production_mw, nuclear_mw, wind_mw, solar_mw, hydro_mw,
        net_inflow_mw,
        co2_g_per_kwh_estimate as co2
    from {{ ref('fct_fr_grid_regional') }}
),

windows as (
    select *,
        -- Average CO2 over the four hours (eight half hours) starting at this one. Null when the day has fewer than eight left.
        if(count(co2) over next_four_hours = 8, avg(co2) over next_four_hours, null) as co2_next_four_hours
    from half_hours
    window next_four_hours as (partition by region_code, local_date order by slot rows between current row and 7 following)
)

select
    local_date,
    region_code,
    region_name,
    logical_and(is_complete_day) as is_complete_day,
    logical_and(is_latest_day) as is_latest_day,
    round(sum(demand_mw) / 2000, 2) as demand_gwh,
    round(sum(production_mw) / 2000, 2) as production_gwh,
    round(sum(nuclear_mw) / 2000, 2) as nuclear_gwh,
    round(sum(wind_mw) / 2000, 2) as wind_gwh,
    round(sum(solar_mw) / 2000, 2) as solar_gwh,
    round(sum(hydro_mw) / 2000, 2) as hydro_gwh,
    round(sum(greatest(-net_inflow_mw, 0)) / 2000, 2) as sent_out_gwh,
    round(sum(greatest(net_inflow_mw, 0)) / 2000, 2) as brought_in_gwh,
    max(demand_mw) as peak_demand_mw,
    round(avg(co2), 1) as co2_g_per_kwh,
    round(max(co2) - min(co2), 1) as co2_spread,
    round(max(if(local_time = '18:00', co2, null)), 1) as co2_at_18h,
    round(min(co2_next_four_hours), 1) as greenest_four_hours_co2,
    if(min(co2_next_four_hours) is null, null, array_agg(local_time order by co2_next_four_hours is null, co2_next_four_hours, slot limit 1)[offset(0)]) as greenest_four_hours_start,
    if(min(co2_next_four_hours) is null, null, array_agg(local_hour order by co2_next_four_hours is null, co2_next_four_hours, slot limit 1)[offset(0)]) as greenest_four_hours_start_hour
from windows
group by 1, 2, 3
