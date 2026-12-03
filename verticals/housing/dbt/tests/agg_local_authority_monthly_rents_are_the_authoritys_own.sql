-- The rent and rent index on a monthly roll-up row are the ONS figures published under the
-- authority's own current code for that month: never a predecessor area's, never an average.
with own_rents as (
    select local_authority_code, period_start as month, average_rent_gbp, rent_index
    from {{ ref('fct_rents') }}
    where area_code_published = local_authority_code
)

select
    agg.local_authority_code,
    agg.month,
    agg.average_rent_gbp,
    own_rents.average_rent_gbp as published_average_rent_gbp,
    agg.rent_index,
    own_rents.rent_index as published_rent_index
from {{ ref('agg_local_authority_monthly') }} agg
left join own_rents using (local_authority_code, month)
where agg.average_rent_gbp is distinct from own_rents.average_rent_gbp
   or agg.rent_index is distinct from own_rents.rent_index
