{{ config(materialized='table') }}
-- A table: it joins the ONS UPRN Directory (about 38 million rows) and ranks about 30 million certificates.
--
-- Each home (UPRN) counts once, by its newest certificate (latest lodgement date; the remaining columns break a
-- tie so the choice never changes between builds), placed in the 2021 neighbourhood the UPRN Directory puts it in.
-- One row per neighbourhood with a certificate (placement_status placed), plus two rows with an empty lsoa_code:
-- not_in_directory (newest certificates whose UPRN the directory does not hold) and no_uprn (every certificate with
-- no UPRN, which cannot be matched to a home or to each other). Each summary is empty when its own base is under
-- 10: the median floor area under 10 homes with a floor area, the rating counts and shares under 10 homes with a
-- rating, the age counts and shares under 10 homes with an age. The counts and the three bases are always given
-- (0 where none). The median floor area is exact (percentile_cont over every
-- certificate with a floor area). Shares are each count over the certificates that have a value.
{%- set ratings = ['a', 'b', 'c', 'd', 'e', 'f', 'g'] %}
{%- set groups = energy_certificate_age_groups() %}
with newest as (
    select *
    from {{ ref('stg_energy_certificates') }}
    where uprn is not null
    qualify row_number() over (
        partition by uprn
        order by lodgement_date desc, inspection_date desc, current_energy_efficiency desc, total_floor_area_m2 desc,
            current_energy_rating, potential_energy_rating, property_type, built_form, construction_age_band, tenure,
            transaction_type, main_fuel, habitable_rooms, local_authority_code, uprn_source
    ) = 1
),

directory as (
    select uprn, lsoa_code
    from {{ ref('stg_onsud') }}
    where uprn in (select uprn from newest)
),

homes as (
    select newest.*, directory.lsoa_code, directory.uprn is not null as is_in_directory
    from newest
    left join directory using (uprn)
),

medians as (
    select distinct
        lsoa_code,
        percentile_cont(total_floor_area_m2, 0.5) over (partition by lsoa_code) as median_floor_area_m2
    from homes
    where lsoa_code is not null and total_floor_area_m2 is not null
),

counts as (
    select
        lsoa_code,
        count(*) as energy_certificates_count,
        countif(total_floor_area_m2 is not null) as energy_certificates_with_floor_area_count,
        countif(current_energy_rating is not null) as energy_certificates_rated_count,
        {%- for r in ratings %}
        countif(current_energy_rating = '{{ r | upper }}') as energy_rating_{{ r }}_count,
        {%- endfor %}
        countif(property_age_group is not null) as energy_certificates_aged_count,
        {%- for g in groups %}
        countif(property_age_group = '{{ g.label }}') as property_age_{{ g.key }}_count{{ ',' if not loop.last }}
        {%- endfor %}
    from homes
    where lsoa_code is not null
    group by 1
),

neighbourhoods as (
    select
        counts.lsoa_code,
        'placed' as placement_status,
        counts.energy_certificates_count,
        {%- for column in energy_certificate_columns() %}
            {%- if column.base is none %}
        counts.{{ column.name }},
            {%- elif column.name == 'median_floor_area_m2' %}
        if(counts.{{ column.base }} >= 10, medians.median_floor_area_m2, null) as median_floor_area_m2,
            {%- elif column.name.endswith('_share') %}
        if(counts.{{ column.base }} >= 10, safe_divide(counts.{{ column.name[:-6] }}_count, counts.{{ column.base }}), null)
            as {{ column.name }}{{ ',' if not loop.last }}
            {%- else %}
        if(counts.{{ column.base }} >= 10, counts.{{ column.name }}, null) as {{ column.name }},
            {%- endif %}
        {%- endfor %}
    from counts
    left join medians using (lsoa_code)
),

unplaced as (
    select 'not_in_directory' as placement_status, count(*) as energy_certificates_count
    from homes
    where not is_in_directory
    union all
    select 'no_uprn', count(*)
    from {{ ref('stg_energy_certificates') }}
    where uprn is null
)

select * from neighbourhoods
union all
select
    cast(null as string) as lsoa_code,
    placement_status,
    energy_certificates_count,
    {%- for column in energy_certificate_columns() %}
    cast(null as {{ column.kind }}) as {{ column.name }}{{ ',' if not loop.last }}
    {%- endfor %}
from unplaced
