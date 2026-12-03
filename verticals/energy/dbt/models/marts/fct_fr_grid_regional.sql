{{ config(partition_by={'field': 'local_date', 'data_type': 'date', 'granularity': 'month'}, cluster_by=['region_code']) }}
-- Each mainland French region every half hour: demand, generation by source, net flow in or out, and an estimate of CO2 intensity.
with half_hours as (
    select
        r.ts as half_hour_utc,
        r.region_code,
        r.region_name,
        r.is_consolidated,
        r.demand_mw,
        r.nuclear_mw, r.wind_mw, r.solar_mw, r.hydro_mw, r.thermal_mw, r.bioenergy_mw,
        r.pumping_mw,
        r.physical_exchange_mw as net_inflow_mw,
        ifnull(r.nuclear_mw, 0) + ifnull(r.wind_mw, 0) + ifnull(r.solar_mw, 0) + ifnull(r.hydro_mw, 0)
            + ifnull(r.thermal_mw, 0) + ifnull(r.bioenergy_mw, 0) as production_mw,
        ifnull(r.thermal_mw, 0) + ifnull(r.bioenergy_mw, 0) as burning_mw
    from {{ ref('stg_rte_eco2mix_regional') }} as r
),

shared as (
    select h.*,
        g.local_date, g.local_time, g.local_hour, g.slot, g.is_complete_day, g.is_latest_day,
        -- France's emissions in the half hour (intensity times output), shared out by each region's burning plant.
        g.co2_g_per_kwh * g.production_mw
            * safe_divide(h.burning_mw, sum(h.burning_mw) over (partition by h.half_hour_utc)) as emissions
    from half_hours as h
    inner join {{ ref('fct_fr_grid') }} as g using (half_hour_utc)
)

select * except (emissions, burning_mw),
    if(production_mw >= 50, least(round(safe_divide(emissions, production_mw), 1), 1200), null) as co2_g_per_kwh_estimate
from shared
