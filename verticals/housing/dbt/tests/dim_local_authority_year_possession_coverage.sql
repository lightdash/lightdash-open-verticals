-- The Ministry of Justice publishes a zero count as an absent row. has_possession_figures is
-- true where the authority has any placed possession row in the year (so the publisher covered
-- it and a missing type is a zero), and false where it has none (its history is unplaced, as
-- Barnsley's before 2025 is, so its counts are unknown). Both cases must occur in the years the
-- publisher covers.
with covered as (
    select distinct local_authority_code, extract(year from period_start) as year
    from {{ ref('fct_possessions') }}
    where local_authority_code is not null
),

source_years as (
    select distinct extract(year from period_start) as year
    from {{ ref('fct_possessions') }}
),

checked as (
    select hub.local_authority_code, hub.year, hub.has_possession_figures, covered.year is not null as is_covered
    from {{ ref('dim_local_authority_year') }} hub
    join source_years using (year)
    left join covered using (local_authority_code, year)
)

select local_authority_code, year, has_possession_figures, is_covered
from checked
where has_possession_figures != is_covered

union all

select 'no covered authority-year', null, null, null
from (select 1)
where not exists (select 1 from checked where has_possession_figures)

union all

select 'no uncovered authority-year', null, null, null
from (select 1)
where not exists (select 1 from checked where not has_possession_figures)
