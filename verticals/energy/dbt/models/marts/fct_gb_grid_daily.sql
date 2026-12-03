-- Great Britain's electricity by day in UK time: how much was supplied to the grid, by source, and its CO2.
-- Each half hour's average megawatts times half an hour is megawatt hours. co2_tonnes is grams per kWh times kWh, so a
-- carbon intensity over any number of days is co2_tonnes over generation, not an average of daily intensities.
with days as (
    select
        uk_date as day,
        count(*) as half_hours,
        sum(generation_mw) / 2000 as generation_gwh,
        sum(co2_g_per_kwh * generation_mw) / 2000 as co2_tonnes,
        sum(gas_mw + coal_mw) / 2000 as fossil_gwh,
        sum(nuclear_mw + wind_mw + solar_mw + hydro_mw + biomass_mw) / 2000 as low_carbon_gwh,
        sum(wind_mw + solar_mw + hydro_mw + biomass_mw) / 2000 as renewable_gwh,
        sum(wind_mw) / 2000 as wind_gwh,
        sum(coal_mw) / 2000 as coal_gwh,
        sum(gas_mw) / 2000 as gas_gwh,
        max(generation_mw) as peak_generation_mw,
        min(co2_g_per_kwh) as cleanest_half_hour_co2,
        max(co2_g_per_kwh) as dirtiest_half_hour_co2
    from {{ ref('stg_neso_generation_mix') }}
    group by uk_date
)

select
    *,
    safe_divide(wind_gwh, generation_gwh) as day_wind_share,
    half_hours >= 46 as is_complete_day,
    day = max(if(half_hours >= 46, day, null)) over () as is_latest_day,
    date_trunc(day, month) = date_trunc(max(if(half_hours >= 46, day, null)) over (), month) as is_current_month,
    -- The day, but only in months NESO has published in full: empty for the month still in progress. Headline cards use it
    -- as their time so they compare the last complete month with the one before, not a few days with a whole month.
    if(
        date_trunc(day, month) < date_trunc(date_add(max(if(half_hours >= 46, day, null)) over (), interval 1 day), month),
        day,
        null
    ) as complete_month_day
from days
