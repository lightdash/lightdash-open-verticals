-- One row per open school in the register (statuses Open and Open, but proposed to close) in six type
-- groups, with its latest Ofsted inspections beside it under both regimes as published, never combined.
-- Ofsted's file covers state-funded schools in England, so independent and Welsh schools have no inspection.
--
-- The previous framework's grades, from the Guidance sheet of Ofsted's management information workbook
-- (state-funded schools, as at 31 October 2026), for overall effectiveness and every sub-judgement:
--   "0 = Insufficient evidence 1 = Outstanding 2 = Good 3 = Requires improvement 4 = Inadequate
--    9 = No judgement Not judged = Used for the overall effectiveness judgement for inspections from
--    September 2024 - November 2025."
-- Only 1 to 4 and Not judged occur in overall effectiveness (the accepted_values test fails on any other).
-- has_overall_grade is true only for 1 to 4: the report card framework (from November 2025) gives no
-- overall grade, so no column puts the two regimes on one scale.
--
-- lsoa_code is the register's own code, or the neighbourhood of the school's postcode where the register
-- has the placeholder 999999999 (the Channel Islands and Isle of Man placeholders belong to schools outside
-- these type groups); it is empty where neither is a 2021 neighbourhood. The neighbourhood comes from the
-- spine, not dim_neighbourhood, because dim_neighbourhood counts schools from this model. is_state_funded
-- follows Ofsted's state-funded schools file, which includes non-maintained special schools and city
-- technology colleges; the register does not say for Welsh schools.
with schools as (
    select *
    from {{ ref('stg_schools_register') }}
    where status in ('Open', 'Open, but proposed to close')
      and establishment_type_group in (
        'Academies', 'Local authority maintained schools', 'Free Schools', 'Special schools',
        'Independent schools', 'Welsh schools'
      )
),

located as (
    select
        schools.*,
        if(schools.lsoa_code in ('999999999', 'L99999999', 'M99999999'), points.lsoa_code, schools.lsoa_code) as resolved_lsoa_code
    from schools
    left join {{ ref('stg_postcode_points') }} points using (postcode_key)
)

select
    located.urn,
    located.establishment_name,
    located.establishment_type,
    located.establishment_type_group,
    located.status,
    located.phase,
    located.statutory_low_age,
    located.statutory_high_age,
    case
        when located.establishment_type_group = 'Welsh schools' then null
        when located.establishment_type in ('Other independent school', 'Other independent special school') then false
        else true
    end as is_state_funded,
    located.pupils,
    neighbourhoods.lsoa_code,
    neighbourhoods.local_authority_code,
    neighbourhoods.country,
    nullif(located.easting, 0) as easting,
    if(located.easting = 0, null, located.northing) as northing,

    -- Previous framework (OEIF), latest graded inspection, 1 September 2019 to 9 November 2025.
    ofsted.latest_oeif_overall_effectiveness as oeif_overall_effectiveness,
    case ofsted.latest_oeif_overall_effectiveness
        when '1' then 'Outstanding'
        when '2' then 'Good'
        when '3' then 'Requires improvement'
        when '4' then 'Inadequate'
        when 'Not judged' then 'Not judged'
    end as oeif_overall_effectiveness_label,
    ofsted.latest_oeif_quality_of_education as oeif_quality_of_education,
    ofsted.latest_oeif_behaviour_and_attitudes as oeif_behaviour_and_attitudes,
    ofsted.latest_oeif_personal_development as oeif_personal_development,
    ofsted.latest_oeif_effectiveness_of_leadership_and_management as oeif_leadership_and_management,
    ofsted.latest_oeif_early_years_provision_where_applicable as oeif_early_years_provision,
    ofsted.latest_oeif_sixth_form_provision_where_applicable as oeif_sixth_form_provision,
    ofsted.latest_oeif_safeguarding_is_effective as oeif_safeguarding_is_effective,
    ofsted.latest_oeif_category_of_concern as oeif_category_of_concern,
    ofsted.inspection_start_date_of_latest_oeif_graded_inspection as oeif_inspection_date,

    -- Report card framework, latest full inspection, from 10 November 2025.
    ofsted.inspection_start_date as report_card_inspection_date,
    ofsted.safeguarding_standards,
    ofsted.category_of_concern as report_card_category_of_concern,
    ofsted.inclusion,
    ofsted.curriculum_and_teaching,
    ofsted.achievement,
    ofsted.attendance_and_behaviour,
    ofsted.personal_development_and_wellbeing,
    ofsted.early_years_where_applicable as early_years,
    ofsted.post_16_provision_where_applicable as post_16_provision,
    ofsted.leadership_and_governance,

    -- Latest ungraded inspection under the previous framework.
    ofsted.ungraded_inspection_overall_outcome as ungraded_inspection_outcome,
    ofsted.date_of_latest_ungraded_inspection as ungraded_inspection_date,

    coalesce(ofsted.latest_oeif_overall_effectiveness in ('1', '2', '3', '4'), false) as has_overall_grade
from located
left join {{ ref('int_neighbourhood_spine') }} neighbourhoods on neighbourhoods.lsoa_code = located.resolved_lsoa_code
left join {{ ref('stg_ofsted_inspections') }} ofsted using (urn)
