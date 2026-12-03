-- Every England and Wales district in the price index should exist in the
-- postcode lookup's current local authorities. If this fails, the two sources
-- are on different code vintages and the ONS code history file is needed.
select distinct i.area_code, i.area_name
from {{ ref('stg_house_price_index') }} i
left join {{ ref('stg_local_authorities') }} la on la.local_authority_code = i.area_code
where regexp_contains(i.area_code, r'^(E06|E07|E08|E09|W06)')
  and la.local_authority_code is null
