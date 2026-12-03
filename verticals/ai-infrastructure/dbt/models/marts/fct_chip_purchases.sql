-- AI chips bought each calendar quarter, one row per owner, chip and quarter, from Epoch AI. "China" is every owner
-- in China together and "Other" every owner Epoch does not name.
select
    concat(owners.owner, '-', owners.chip_type, '-', cast(owners.quarter as string)) as chip_purchase_id,
    owners.quarter,
    extract(year from owners.quarter) as year,
    owners.owner as epoch_owner,
    case owners.owner
        when 'Other' then 'Everyone else'
        when 'China' then 'Owners in China'
        else coalesce(companies.company, owners.owner)
    end as owner,
    companies.ticker,
    owners.designer,
    owners.chip_type,
    owners.owner = companies.epoch_short_name and companies.ticker is not null as is_cloud_company,
    owners.is_incomplete,
    owners.quarter <= reported.last_reported_quarter as is_reported_quarter,
    owners.units,
    owners.units_low,
    owners.units_high,
    owners.h100_equivalents,
    owners.h100_equivalents_low,
    owners.h100_equivalents_high,
    owners.power_mw
from {{ ref('stg_epoch_chip_owners') }} owners
-- The last quarter Epoch has counted in full: it has ended and no row in it or before it is marked incomplete, apart
-- from the first year, when some chips were only starting to be counted.
cross join (
    select max(quarter) as last_reported_quarter
    from (
        select quarter, logical_or(is_incomplete) as is_incomplete
        from {{ ref('stg_epoch_chip_owners') }}
        where date_add(quarter, interval 3 month) <= current_date()
        group by quarter
    )
    where quarter < coalesce((select min(quarter) from {{ ref('stg_epoch_chip_owners') }} where is_incomplete and quarter >= '2023-01-01'), date '2100-01-01')
) reported
left join {{ ref('companies') }} companies on owners.owner = companies.epoch_short_name
