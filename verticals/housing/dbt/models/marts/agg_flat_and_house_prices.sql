-- One row per local authority in England and Wales and month, from January 2005: the official
-- house price index's average price of a flat, a terraced house and a semi-detached house, and
-- the extra a flat owner would need to move up to each. Prices are averages for the authority,
-- so the step up is a guide to the area, not the gap between any two homes. Never summed.
select
    area_code as local_authority_code,
    month,
    flat_price as flat_price_gbp,
    terraced_price as terraced_price_gbp,
    semi_detached_price as semi_detached_price_gbp,
    terraced_price - flat_price as step_up_to_terraced_gbp,
    semi_detached_price - flat_price as step_up_to_semi_detached_gbp
from {{ ref('fct_house_price_index') }}
where is_england_wales_local_authority
  and month >= date '2005-01-01'
  and flat_price is not null
