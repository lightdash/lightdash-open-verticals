-- The 35,672 2021 neighbourhoods (LSOAs) in England and Wales, with their parent areas, names, a centre point
-- and what is known about the area. Every share sits beside the counts it comes from, so a metric can recompute
-- it for any larger area; a published percentage, score or rank is never averaged.
--
-- Census 2021: each group from one topic summary table, with that table's own total (census_groups macro).
-- Deprivation: the English index for English rows and the Welsh index for Welsh rows, never both, never compared.
-- No Welsh domain decile is derived: the Welsh Government publishes only domain ranks.
-- Broadband: Ofcom counts summed over output areas, over summed All Premises.
-- Connectivity: the DfT purpose `overall` scores as published (mode `overall` is the single Overall score).
-- Flood: England only. English rows count residential UPRNs at risk (0 where none) over the Valuation Office's
-- dwelling count; Welsh rows have flood_data_published false and every flood count and share empty.
-- Schools: inspection counts are empty for Wales, which Ofsted does not inspect.
-- Stops: placed by nearest postcode (int_stop_neighbourhood), 0 where none.
-- Energy certificates: each home's newest certificate, placed by its UPRN (int_neighbourhood_energy_certificates),
-- 0 where none; each summary is empty when its own base (homes with a floor area, a rating or an age) is under
-- 10. The snapshot date is the bulk file's lastUpdated date, from the load log.
{%- set groups = census_groups() %}
{%- set english_domains = ['income', 'employment', 'education', 'health', 'crime', 'barriers_to_housing', 'living_environment'] %}
{%- set welsh_domains = ['income', 'employment', 'health', 'education', 'access_to_services', 'housing', 'community_safety', 'physical_environment'] %}
{%- set connectivity_modes = ['walking', 'cycling', 'public_transport', 'driving'] %}
{%- set broadband = ['premises_gigabit', 'premises_superfast', 'premises_ultrafast_300', 'premises_without_decent_broadband'] %}
{%- set flood_bands = {'high': 'High', 'medium': 'Medium', 'low': 'Low', 'very_low': 'Very low'} %}
{%- set stops = ['bus_stops_count', 'rail_stations_count', 'metro_and_tram_stops_count', 'ferry_terminals_count', 'airports_count', 'taxi_ranks_count'] %}
with connectivity as (
    select
        lsoa_code,
        max(if(mode = 'overall', score, null)) as transport_connectivity_score,
        {%- for mode in connectivity_modes %}
        max(if(mode = '{{ mode }}', score, null)) as transport_connectivity_{{ mode }}_score{{ ',' if not loop.last }}
        {%- endfor %}
    from {{ ref('stg_transport_connectivity') }}
    where purpose = 'overall'
    group by 1
),

flood as (
    select
        lsoa_code,
        {%- for band, published in flood_bands.items() %}
        sum(if(risk_band = '{{ published }}', properties, 0)) as properties_at_flood_risk_{{ band }}{{ ',' if not loop.last }}
        {%- endfor %}
    from {{ ref('int_neighbourhood_flood') }}
    where placement_status = 'placed'
    group by 1
),

dwellings as (
    select area_code as lsoa_code, all_properties as properties_total
    from {{ ref('stg_voa_council_tax_stock_band') }}
    where area_level = 'neighbourhood'
),

energy_certificates as (
    select * except (placement_status)
    from {{ ref('int_neighbourhood_energy_certificates') }}
    where placement_status = 'placed'
),

energy_certificates_snapshot as (
    select safe_cast(regexp_extract(edition, r'(\d{4}-\d{2}-\d{2})') as date) as snapshot_date
    from {{ ref('stg_load_log') }}
    where table_name = 'energy_certificates' and status = 'success'
    qualify row_number() over (order by loaded_at desc) = 1
)

select
    spine.lsoa_code,
    spine.lsoa_name,
    spine.msoa_code,
    spine.msoa_name,
    spine.local_authority_code,
    spine.region_code,
    spine.country,
    spine.police_force_area_code,
    spine.latitude,
    spine.longitude,
    authorities.local_authority_name,
    forces.police_force_area_name,

    -- Census 2021
{%- for g in groups %}
    census.{{ g.total }},
    {%- for part in g.parts %}
    census.{{ part }},
    safe_divide(census.{{ part }}, census.{{ g.total }}) as {{ part }}_share,
    {%- endfor %}
{%- endfor %}

    -- Deprivation, one nation per row
    english.imd_decile as english_deprivation_decile,
    english.imd_rank as english_deprivation_rank,
{%- for domain in english_domains %}
    english.{{ domain }}_decile as english_{{ domain }}_deprivation_decile,
{%- endfor %}
    welsh.overall_decile as welsh_deprivation_decile,
    welsh.overall_rank as welsh_deprivation_rank,
    welsh.overall_deprivation_group as welsh_deprivation_group,
{%- for domain in welsh_domains %}
    welsh.{{ domain }}_rank as welsh_{{ domain }}_deprivation_rank,
{%- endfor %}

    -- Broadband
    broadband.premises,
{%- for column in broadband %}
    broadband.{{ column }},
    safe_divide(broadband.{{ column }}, broadband.premises) as {{ column }}_share,
{%- endfor %}

    -- Transport connectivity
    connectivity.transport_connectivity_score,
{%- for mode in connectivity_modes %}
    connectivity.transport_connectivity_{{ mode }}_score,
{%- endfor %}

    -- Flood risk, England only
    spine.country = 'England' as flood_data_published,
{%- for band in flood_bands %}
    if(spine.country = 'England', coalesce(flood.properties_at_flood_risk_{{ band }}, 0), null) as properties_at_flood_risk_{{ band }},
    if(spine.country = 'England', safe_divide(coalesce(flood.properties_at_flood_risk_{{ band }}, 0), dwellings.properties_total), null)
        as properties_at_flood_risk_{{ band }}_share,
{%- endfor %}
    dwellings.properties_total,

    -- Schools
    coalesce(schools.schools_count, 0) as schools_count,
    if(spine.country = 'England', coalesce(schools.schools_with_overall_grade_count, 0), null) as schools_with_overall_grade_count,
    if(spine.country = 'England', coalesce(schools.schools_good_or_outstanding_count, 0), null) as schools_good_or_outstanding_count,
    if(spine.country = 'England', safe_divide(schools.schools_good_or_outstanding_count, schools.schools_with_overall_grade_count), null)
        as schools_good_or_outstanding_share,

    -- Public transport stops, placed by nearest postcode
{%- for column in stops %}
    coalesce(stop_counts.{{ column }}, 0) as {{ column }},
{%- endfor %}

    -- Energy performance certificates, each home's newest, placed by UPRN
    energy_certificates_snapshot.snapshot_date as energy_certificates_snapshot_date,
    concat(cast(extract(day from energy_certificates_snapshot.snapshot_date) as string), ' ',
        format_date('%B %Y', energy_certificates_snapshot.snapshot_date)) as energy_certificates_snapshot_label,
    coalesce(energy_certificates.energy_certificates_count, 0) as energy_certificates_count,
{%- for column in energy_certificate_columns() %}
    {%- if column.base is none %}
    coalesce(energy_certificates.{{ column.name }}, 0) as {{ column.name }}{{ ',' if not loop.last }}
    {%- else %}
    energy_certificates.{{ column.name }}{{ ',' if not loop.last }}
    {%- endif %}
{%- endfor %}
from {{ ref('int_neighbourhood_spine') }} spine
left join {{ ref('stg_local_authorities') }} authorities using (local_authority_code)
left join {{ ref('police_force_areas') }} forces using (police_force_area_code)
left join {{ ref('int_neighbourhood_census') }} census using (lsoa_code)
left join {{ ref('stg_english_deprivation') }} english using (lsoa_code)
left join {{ ref('stg_welsh_deprivation') }} welsh using (lsoa_code)
left join {{ ref('int_neighbourhood_broadband') }} broadband using (lsoa_code)
left join connectivity using (lsoa_code)
left join flood using (lsoa_code)
left join dwellings using (lsoa_code)
left join {{ ref('int_neighbourhood_schools') }} schools using (lsoa_code)
left join {{ ref('int_neighbourhood_stops') }} stop_counts using (lsoa_code)
left join energy_certificates using (lsoa_code)
left join energy_certificates_snapshot on true
