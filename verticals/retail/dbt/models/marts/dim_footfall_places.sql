-- One row per place the ONS footfall series cover: the UK, its four nations, the nine English regions and the three
-- kinds of place. The hub that joins the weekly shop visits (fct_footfall_weeks) to CDRC's retail centres
-- (dim_retail_centres), by kind of place or by region.
select distinct
    series as place,
    series_group as place_group,
    series_order as place_order
from {{ ref('fct_footfall_weeks') }}
