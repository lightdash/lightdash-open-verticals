-- Ember's monthly electricity data as loaded: one row per area, month and source. Countries carry an ISO code;
-- Ember's regions (EU, Europe, World and so on) do not, so they are keyed on their name.
select
    coalesce(iso3, area) as country_code,
    area,
    area_type = 'Region' as is_region,
    month as month_start,
    source,
    is_aggregate,
    generation_twh,
    share_of_generation_pct,
    emissions_mtco2e,
    emissions_intensity_g_per_kwh,
    continent,
    ember_region,
    is_eu_member,
    is_oecd_member
from {{ source('raw', 'ember_generation_monthly') }}
