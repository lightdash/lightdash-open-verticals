-- One row per 2021 neighbourhood with an open school in dim_school: how many schools, how many have an overall
-- grade under Ofsted's old framework (has_overall_grade, grades 1 to 4) and how many of those are Good or
-- Outstanding. That grade is the school's last overall grade under the old framework; about 1,900 schools have
-- had a report card inspection since, which gives no overall grade, so the grade may predate it.
select
    lsoa_code,
    count(*) as schools_count,
    countif(has_overall_grade) as schools_with_overall_grade_count,
    countif(has_overall_grade and oeif_overall_effectiveness in ('1', '2')) as schools_good_or_outstanding_count
from {{ ref('dim_school') }}
where lsoa_code is not null
group by 1
