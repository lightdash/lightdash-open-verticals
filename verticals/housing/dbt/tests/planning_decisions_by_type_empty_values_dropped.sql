{{ config(severity='warn') }}
-- Staging drops the empty values of the planning by-type table (about 976,000 rows of
-- 3.98 million). Warns with the count, so the number in the README can be checked.
select
    count(*) as dropped_rows,
    (select count(*) from {{ ref('stg_planning_decisions_by_type') }}) as kept_rows
from {{ source('raw', 'planning_decisions_by_type') }}
where value is null
