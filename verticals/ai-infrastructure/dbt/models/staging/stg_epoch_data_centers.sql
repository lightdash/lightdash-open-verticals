-- The largest AI data centres, one row per data centre. Epoch tags owners with how sure it is (#confident, #likely,
-- #speculative); the tag is split off the first owner listed.
select
    name as data_centre,
    nullif(trim(regexp_replace(split(owner, ',')[safe_offset(0)], r'#\w+', '')), '') as owner,
    nullif(regexp_extract(split(owner, ',')[safe_offset(0)], r'#(\w+)'), '') as owner_confidence,
    nullif(trim(regexp_replace(users, r'\s*#\w+', '')), '') as users,
    nullif(project, '') as project,
    nullif(country, '') as country,
    nullif(address, '') as address,
    h100_equivalents,
    power_mw,
    capital_cost_usd_bn * 1e9 as capital_cost_usd,
    nullif(chip_types, '') as chip_types,
    nullif(trim(regexp_replace(investors, r'\s*#\w+', '')), '') as investors,
    nullif(trim(regexp_replace(construction_companies, r'\s*#\w+', '')), '') as construction_companies,
    nullif(trim(regexp_replace(energy_companies, r'\s*#\w+', '')), '') as energy_companies
from {{ source('raw', 'epoch_data_centers') }}
