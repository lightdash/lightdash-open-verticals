-- One row per TOP500 list and rank, as published, speeds in teraflops.
select
    list_date,
    rank,
    nullif(system_id, '') as system_id,
    name,
    computer,
    site,
    manufacturer,
    country,
    continent,
    installed_year,
    segment,
    total_cores,
    accelerator_cores,
    rmax_tflops,
    rpeak_tflops,
    power_kw,
    processor,
    nullif(accelerator, '') as accelerator
from {{ source('raw', 'top500_systems') }}
