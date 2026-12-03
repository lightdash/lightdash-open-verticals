-- CDRC's UK retail centres, one row each, with the typology and open indicators for the centres that have them
-- (those with at least 50 retail units). The boundary file and the hierarchy name two levels differently; the
-- hierarchy's names are used.
select
    c.rc_id,
    c.rc_name,
    case c.classification
        when 'Market Town' then 'Market Town Centre'
        when 'Large Shopping Centre' then 'Large Out of Town Shopping Centre'
        when 'Small Shopping Centre' then 'Small Out of Town Shopping Centre'
        else c.classification
    end as classification,
    c.country,
    c.region,
    c.h3_cells,
    c.retail_units,
    c.area_km2,
    c.latitude,
    c.longitude,
    t.supergroup_id,
    t.supergroup_name,
    t.group_id,
    t.group_name,
    i.clone_town_score,
    i.supply_vulnerability_index,
    i.online_exposure_index,
    i.e_resilience_index,
    i.drive_time_catchment_imd_score,
    i.walking_catchment_imd_score
from {{ source('raw', 'cdrc_retail_centres') }} c
left join {{ source('raw', 'cdrc_typology') }} t using (rc_id)
left join {{ source('raw', 'cdrc_indicators') }} i using (rc_id)
