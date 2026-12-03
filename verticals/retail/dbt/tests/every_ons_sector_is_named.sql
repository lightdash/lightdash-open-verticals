-- Every "all businesses" sector ONS publishes must have a plain name in the ons_sectors seed, and every seed row
-- must match a published sector, so a renamed sector cannot drop out of the charts unnoticed.
with published as (
    select distinct published_sector
    from {{ ref('stg_ons_pounds_values') }}
    where sheet = 'ValNSAWD'
      and not regexp_contains(published_sector, r'(Large|Small) Businesses')
),

named as (
    select published_sector from {{ ref('ons_sectors') }}
)

select coalesce(published.published_sector, named.published_sector) as published_sector,
       if(named.published_sector is null, 'published but not named', 'named but not published') as problem
from published
full outer join named using (published_sector)
where published.published_sector is null or named.published_sector is null
