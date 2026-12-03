-- The Taunton Deane chain: Taunton Deane (E07000190) became Somerset West and
-- Taunton (E07000246) in 2019, which became Somerset (E06000066) in 2023. Two
-- steps, ending on the current code. The same district under its pre-2009 code (40UE)
-- takes three steps. first_link_date and last_link_date are the dates of the first and last
-- link followed. Fails with a row
-- for each expectation that does not hold.
with expected as (
    select 'E07000190' as published_code, 2 as steps, date '2019-04-01' as first_link_date, date '2023-04-01' as last_link_date
    union all
    select '40UE', 3, date '2009-01-01', date '2023-04-01'
)
select
    expected.published_code,
    mapping.current_code,
    mapping.steps,
    mapping.mapping_status,
    mapping.first_link_date,
    mapping.last_link_date
from expected
left join {{ ref('int_local_authority_current') }} mapping using (published_code)
where mapping.published_code is null
   or mapping.mapping_status != 'mapped'
   or mapping.current_code != 'E06000066'
   or mapping.steps != expected.steps
   or mapping.first_link_date != expected.first_link_date
   or mapping.last_link_date != expected.last_link_date
