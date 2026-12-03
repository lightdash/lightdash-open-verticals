{{ config(severity='warn') }}
-- English neighbourhoods where more homes are at risk of flooding than the Valuation Office counts there. The
-- Environment Agency counts residential address points (UPRNs) and the Valuation Office counts dwellings on the
-- council tax list. They part where holiday and caravan parks hold residential properties that are not on the
-- council tax list (East Lindsey 010D, Ingoldmells, has 6,495 homes at risk and 1,180 dwellings). Warns so
-- the list shows in the build output; the README gives the count.
select
    lsoa_code,
    lsoa_name,
    properties_at_flood_risk_high + properties_at_flood_risk_medium + properties_at_flood_risk_low
        + properties_at_flood_risk_very_low as properties_at_flood_risk,
    properties_total
from {{ ref('dim_neighbourhood') }}
where properties_at_flood_risk_high + properties_at_flood_risk_medium + properties_at_flood_risk_low
    + properties_at_flood_risk_very_low > properties_total
