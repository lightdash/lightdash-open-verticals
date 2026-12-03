select
    la.local_authority_code,
    la.local_authority_name,
    la.region_code,
    coalesce(regions.region_name, la.country) as region_name,
    la.country
from {{ ref('stg_local_authorities') }} la
left join {{ ref('stg_regions') }} regions using (region_code)
