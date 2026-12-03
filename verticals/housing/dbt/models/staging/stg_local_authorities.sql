-- Current local authorities. England and Wales are taken from the postcodes themselves so
-- the list always matches the lookup's codes; names come from the bundled names file, and a
-- code newer than that file falls back to showing its code. The postcode lookup carries no
-- Northern Irish postcodes (they need a separate licence) and is filtered to England and
-- Wales, so Scotland's 32 council areas (S12) and Northern Ireland's 11 councils (N09) are
-- added from the same names file, with no region.
with codes as (
    select
        local_authority_code,
        any_value(region_code) as region_code,
        any_value(country) as country
    from {{ ref('stg_postcodes') }}
    group by 1
)
select
    codes.local_authority_code,
    coalesce(names.name, codes.local_authority_code) as local_authority_name,
    names.name is not null as has_published_name,
    codes.region_code,
    codes.country
from codes
left join {{ source('raw', 'local_authority_names') }} names on names.code = codes.local_authority_code

union all

select
    code as local_authority_code,
    name as local_authority_name,
    true as has_published_name,
    cast(null as string) as region_code,
    if(starts_with(code, 'S12'), 'Scotland', 'Northern Ireland') as country
from {{ source('raw', 'local_authority_names') }}
where regexp_contains(code, r'^(S12|N09)\d{6}$')
