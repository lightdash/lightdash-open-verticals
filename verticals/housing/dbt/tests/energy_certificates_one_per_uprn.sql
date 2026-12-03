-- Each home counts once, by its newest certificate: the certificates counted with a UPRN (placed in a
-- neighbourhood or not in the ONS UPRN Directory) are exactly the distinct UPRNs in staging, the ones without a
-- UPRN are every staged row without one, and the placed ones add up to the counts on dim_neighbourhood.
with staged as (
    select count(distinct uprn) as uprns, countif(uprn is null) as without_uprn
    from {{ ref('stg_energy_certificates') }}
),

counted as (
    select
        sum(if(placement_status in ('placed', 'not_in_directory'), energy_certificates_count, 0)) as uprns,
        sum(if(placement_status = 'no_uprn', energy_certificates_count, 0)) as without_uprn,
        sum(if(placement_status = 'placed', energy_certificates_count, 0)) as placed
    from {{ ref('int_neighbourhood_energy_certificates') }}
),

dim as (
    select sum(energy_certificates_count) as placed from {{ ref('dim_neighbourhood') }}
)

select staged.uprns, counted.uprns as counted_uprns, staged.without_uprn, counted.without_uprn as counted_without_uprn,
    counted.placed, dim.placed as on_dim
from staged
cross join counted
cross join dim
where staged.uprns != counted.uprns
   or staged.without_uprn != counted.without_uprn
   or counted.placed != dim.placed
