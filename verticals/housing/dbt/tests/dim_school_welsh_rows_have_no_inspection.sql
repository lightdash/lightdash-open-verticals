-- Ofsted inspects schools in England only, so no Welsh school carries an Ofsted judgement or date.
select urn, establishment_name
from {{ ref('dim_school') }}
where (establishment_type_group = 'Welsh schools' or country = 'Wales')
  and (
    oeif_overall_effectiveness is not null
    or oeif_inspection_date is not null
    or report_card_inspection_date is not null
    or safeguarding_standards is not null
    or ungraded_inspection_outcome is not null
    or ungraded_inspection_date is not null
  )
