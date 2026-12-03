-- MHCLG domestic energy performance certificates, England and Wales, one row per certificate lodged since 2008,
-- expired and replaced ones included, so a home can have several. The address and postcode fields are never
-- loaded. Markers for a value not recorded or not valid are already empty in raw.
--
-- current_energy_efficiency is the SAP score behind the rating (1 to 100 for almost every certificate; about
-- 17,000 above 100, which the publisher's limitations page calls extreme values). property_age_group puts the
-- construction age band, a band or on newer certificates a single year, into the groups of
-- energy_certificate_age_groups(). A single year is grouped only when it is plausible, from 1500 to the lodgement
-- year; an implausible one (0100, a year after the lodgement year such as 2090), a number that is not a four-digit
-- year (0, 200, 20013) and Not applicable are empty, never Before 1900. A floor area of 0 (about 1,900 certificates) is empty.
{%- set groups = energy_certificate_age_groups() %}
with typed as (
    select
        safe_cast(UPRN as int64) as uprn,
        nullif(UPRN_SOURCE, '') as uprn_source,
        safe_cast(LODGEMENT_DATE as date) as lodgement_date,
        safe_cast(INSPECTION_DATE as date) as inspection_date,
        nullif(upper(CURRENT_ENERGY_RATING), '') as current_energy_rating,
        safe_cast(CURRENT_ENERGY_EFFICIENCY as int64) as current_energy_efficiency,
        nullif(upper(POTENTIAL_ENERGY_RATING), '') as potential_energy_rating,
        if(safe_cast(TOTAL_FLOOR_AREA as float64) > 0, safe_cast(TOTAL_FLOOR_AREA as float64), null) as total_floor_area_m2,
        nullif(PROPERTY_TYPE, '') as property_type,
        nullif(BUILT_FORM, '') as built_form,
        nullif(CONSTRUCTION_AGE_BAND, '') as construction_age_band,
        nullif(TENURE, '') as tenure,
        nullif(TRANSACTION_TYPE, '') as transaction_type,
        nullif(MAIN_FUEL, '') as main_fuel,
        case MAINS_GAS_FLAG when 'Y' then true when 'N' then false end as has_mains_gas,
        safe_cast(NUMBER_HABITABLE_ROOMS as int64) as habitable_rooms,
        nullif(LOCAL_AUTHORITY, '') as local_authority_code
    from {{ source('raw', 'energy_certificates') }}
),

banded as (
    select
        *,
        case
            when regexp_contains(lower(construction_age_band), r'before 1900|pre-1900') then 1899
            when lower(construction_age_band) = 'post-2006' then 2007
            when regexp_contains(construction_age_band, r'^\d{4}$')
                then if(cast(construction_age_band as int64) between 1500 and extract(year from lodgement_date),
                    cast(construction_age_band as int64), null)
            -- a band: 1900-1929, 2007 onwards, with or without the England and Wales prefix
            else safe_cast(regexp_extract(construction_age_band, r'(?:^|: )(\d{4})(?:-\d{4}| onwards)$') as int64)
        end as age_band_start_year
    from typed
)

select
    * except (age_band_start_year),
    case
        when age_band_start_year is null then null
    {%- for group in groups | reverse %}
        {%- if group.start is none %}
        else '{{ group.label }}'
        {%- else %}
        when age_band_start_year >= {{ group.start }} then '{{ group.label }}'
        {%- endif %}
    {%- endfor %}
    end as property_age_group
from banded
