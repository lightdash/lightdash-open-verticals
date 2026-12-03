-- The world's large AI computing clusters: one row per cluster, or per phase of one built in phases.
-- A phase's figures are the whole cluster at that point, so `added_` columns subtract the phase before. Add up
-- `added_` columns to count computing power coming online; use the others to compare clusters.
with clusters as (
    select * from {{ ref('stg_epoch_gpu_clusters') }}
)

select
    clusters.cluster,
    clusters.status,
    clusters.certainty,
    case clusters.country
        when 'United States of America' then 'United States'
        when 'Philippines (the)' then 'Philippines'
        else coalesce(clusters.country, 'Not known')
    end as country,
    case
        when clusters.country = 'United States of America' then 'United States'
        when clusters.country in ('China', 'Hong Kong') then 'China'
        when clusters.country is null then 'Not known'
        else 'Rest of the world'
    end as country_group,
    clusters.owner,
    coalesce(companies.company, trim(split(clusters.owner, ',')[offset(0)]), 'Not known') as owner_company,
    companies.ticker,
    clusters.users,
    clusters.sector,
    clusters.first_operational_date,
    date_trunc(clusters.first_operational_date, quarter) as first_operational_quarter,
    extract(year from clusters.first_operational_date) as first_operational_year,
    clusters.primary_chip,
    clusters.chip_supplier,
    clusters.builds_upon,
    clusters.superseded_by,
    clusters.superseded_by is null as is_latest_phase,
    clusters.total_chips,
    clusters.h100_equivalents,
    clusters.power_capacity_mw,
    clusters.hardware_cost_usd,
    greatest(clusters.h100_equivalents - coalesce(before.h100_equivalents, 0), 0) as added_h100_equivalents,
    greatest(clusters.power_capacity_mw - coalesce(before.power_capacity_mw, 0), 0) as added_power_capacity_mw,
    greatest(clusters.hardware_cost_usd - coalesce(before.hardware_cost_usd, 0), 0) as added_hardware_cost_usd,
    clusters.latitude,
    clusters.longitude
from clusters
left join clusters before on clusters.builds_upon = before.cluster
left join {{ ref('companies') }} companies on trim(split(clusters.owner, ',')[offset(0)]) = companies.epoch_owner
