-- AI chips sold each calendar quarter, by designer and chip, as Epoch AI estimates them. Low and high are Epoch's
-- 5th and 95th percentiles.
select
    designer,
    chip_type,
    start_date as quarter,
    is_incomplete,
    units,
    units_low,
    units_high,
    h100_equivalents,
    h100_equivalents_low,
    h100_equivalents_high,
    total_power_w / 1e6 as power_mw,
    chip_cost_usd,
    cost_usd
from {{ source('raw', 'epoch_chip_sales') }}
