{{ config(tags=['freshness']) }}
-- The Department for Education publishes the register as a new file every day, and the weekly run
-- loads it, so the newest file is at most a week old. This reads the file date the loader recorded
-- as the edition (`2026-11-28`). Fails at 21 days: two weekly runs missed.
select max(safe.parse_date('%Y-%m-%d', edition)) as newest_file
from {{ ref('stg_load_log') }}
where table_name = 'schools_register' and status = 'success'
having max(safe.parse_date('%Y-%m-%d', edition)) is null
    or date_diff(current_date(), max(safe.parse_date('%Y-%m-%d', edition)), day) > 21
