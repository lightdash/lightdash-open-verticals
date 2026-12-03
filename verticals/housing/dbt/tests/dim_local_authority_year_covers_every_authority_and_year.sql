-- The hub holds every current authority for every calendar year from 1995 to this year, once,
-- so every fact joined to it finds its authority-year.
with expected as (
    select local_authority_code, year
    from {{ ref('dim_local_authority') }}
    cross join unnest(generate_array(1995, extract(year from current_date()))) as year
)

select coalesce(e.local_authority_code, h.local_authority_code) as local_authority_code, coalesce(e.year, h.year) as year
from expected e
full outer join {{ ref('dim_local_authority_year') }} h
    on h.local_authority_code = e.local_authority_code and h.year = e.year
where e.local_authority_code is null or h.local_authority_code is null
