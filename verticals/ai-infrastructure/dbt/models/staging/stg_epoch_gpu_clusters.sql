-- One row per cluster or phase of a cluster, as Epoch AI lists them.
select
    name as cluster,
    status,
    certainty,
    nullif(country, '') as country,
    nullif(owner, '') as owner,
    nullif(users, '') as users,
    nullif(sector, '') as sector,
    first_operational_date,
    nullif(primary_chip, '') as primary_chip,
    nullif(chip_supplier, '') as chip_supplier,
    total_chips,
    h100_equivalents,
    power_capacity_mw,
    hardware_cost_usd,
    nullif(builds_upon, '') as builds_upon,
    nullif(superseded_by, '') as superseded_by,
    latitude,
    longitude
from {{ source('raw', 'epoch_gpu_clusters') }}
