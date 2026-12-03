-- Dated observations and plans for each data centre. Costs are converted from billions of 2025 dollars to dollars.
select
    data_center as data_centre,
    observed_on,
    nullif(construction_status, '') as construction_status,
    buildings_operational,
    it_power_mw,
    power_mw,
    h100_equivalents,
    capital_cost_usd_bn * 1e9 as capital_cost_usd,
    compute_cost_usd_bn * 1e9 as compute_cost_usd,
    construction_cost_usd_bn * 1e9 as construction_cost_usd,
    operating_cost_usd_bn * 1e9 as annual_operating_cost_usd,
    water_use_mgd
from {{ source('raw', 'epoch_data_center_timelines') }}
