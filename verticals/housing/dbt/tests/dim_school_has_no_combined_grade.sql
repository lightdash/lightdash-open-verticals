-- has_overall_grade is true exactly when the previous framework's overall effectiveness is a grade 1 to 4,
-- so Not judged and report card schools (which have no overall grade) never pass as graded.
select 'has_overall_grade does not match a grade 1 to 4' as problem, urn, oeif_overall_effectiveness, safeguarding_standards
from {{ ref('dim_school') }}
where has_overall_grade != coalesce(oeif_overall_effectiveness in ('1', '2', '3', '4'), false)

union all

select 'report card school with no old grade marked graded', urn, oeif_overall_effectiveness, safeguarding_standards
from {{ ref('dim_school') }}
where report_card_inspection_date is not null
  and oeif_overall_effectiveness is null
  and has_overall_grade
