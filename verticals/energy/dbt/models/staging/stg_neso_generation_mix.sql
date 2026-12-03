-- Great Britain's grid every half hour, with the half hour placed on its day in UK time.
select
    half_hour_utc,
    date(timestamp(half_hour_utc), 'Europe/London') as uk_date,
    gas_mw, coal_mw, nuclear_mw, wind_mw + embedded_wind_mw as wind_mw, hydro_mw, imports_mw, biomass_mw, other_mw,
    solar_mw, storage_mw, generation_mw, carbon_intensity as co2_g_per_kwh
from {{ source('raw', 'neso_generation_mix') }}
