-- One row per UK retail centre, from the Consumer Data Research Centre: what kind of centre it is, where, how many
-- shops it has, and, for the 1,245 centres with at least 50 retail units, its 2022 typology and open indicators.
-- Each centre also carries the ONS footfall series it belongs to, by kind of place and by region, so the semantic
-- layer can set CDRC's centres beside the weekly shop visits through dim_footfall_places.
with ranked as (
    select
        *,
        -- 1 for the centres whose catchments (by drive time) are least deprived, 5 for the most deprived
        if(drive_time_catchment_imd_score is null, null,
           ntile(5) over (partition by drive_time_catchment_imd_score is null order by drive_time_catchment_imd_score)) as deprivation_quintile
    from {{ ref('stg_cdrc_retail_centres') }}
)

select
    r.rc_id,
    r.rc_name,
    -- the name without its bracketed region, parts separated by commas: 'Hessle Road, Dairycoates, City of Kingston upon Hull'
    -- (a few repeated names end in ' - 1', which is kept so every centre's name is its own)
    trim(replace(regexp_replace(r.rc_name, r'\s*\([^()]*\)(\s*-\s*\d+)?$', r'\1'), ';', ',')) as centre_name,
    -- the place the name ends with, before the bracketed region: usually the local authority area
    trim(regexp_extract(r.rc_name, r'([^;,]*)\s*\([^()]*\)(?:\s*-\s*\d+)?$')) as local_area,
    r.classification,
    h.hierarchy_order,
    h.summary as classification_summary,
    h.colour as classification_colour,
    case
        when r.classification in ('Regional Centre', 'Major Town Centre', 'Town Centre', 'Market Town Centre') then 'Town and city centres'
        when r.classification in ('District Centre', 'Local Centre', 'Small Local Centre') then 'Local centres'
        when r.classification in ('Large Retail Park', 'Small Retail Park') then 'Retail parks'
    end as footfall_kind_of_place,
    r.country,
    r.region,
    r.region as footfall_region,
    r.h3_cells,
    r.retail_units,
    r.area_km2,
    r.latitude,
    r.longitude,
    r.supergroup_id is not null as has_indicators,
    r.supergroup_name,
    r.group_name,
    r.clone_town_score / 100 as clone_town_share,
    r.supply_vulnerability_index,
    r.online_exposure_index,
    r.e_resilience_index,
    r.drive_time_catchment_imd_score,
    r.walking_catchment_imd_score,
    r.deprivation_quintile,
    case r.deprivation_quintile
        when 1 then '1 Least deprived fifth'
        when 2 then '2'
        when 3 then '3'
        when 4 then '4'
        when 5 then '5 Most deprived fifth'
    end as deprivation_quintile_label
from ranked r
left join {{ source('raw', 'cdrc_classification_hierarchy') }} h using (classification)
