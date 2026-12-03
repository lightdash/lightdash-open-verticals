-- AI chips bought each calendar quarter, by owner, designer and chip, as Epoch AI estimates them.
select
    owner,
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
    total_power_w / 1e6 as power_mw
from {{ source('raw', 'epoch_chip_owners') }}
