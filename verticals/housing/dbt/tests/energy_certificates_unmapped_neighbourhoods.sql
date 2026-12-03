{{ config(severity='warn') }}
-- Newest certificates that are not placed in a neighbourhood: those with no UPRN, and those whose UPRN the ONS UPRN
-- Directory does not hold. Warns so the counts show in the build output; the README gives them.
select placement_status, energy_certificates_count
from {{ ref('int_neighbourhood_energy_certificates') }}
where placement_status != 'placed'
