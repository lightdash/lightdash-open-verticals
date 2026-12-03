-- Environment Agency properties in areas at risk of flooding from rivers and sea, England only, one row
-- per property at risk. Only properties at risk are listed, so there is no denominator here. uprn is
-- empty on about 242,000 rows, almost all non-residential or unclassified; they are kept so band totals
-- reconcile. property_type is RES (residential), NRP (non-residential) or UNC (unclassified). Bands take
-- flood defences into account: High is 3.3% or more chance a year, Medium 1% to 3.3%, Low 0.1% to 1%,
-- Very low under 0.1%.
select
    uprn,
    property_type,
    risk_band
from {{ source('raw', 'flood_risk_properties') }}
