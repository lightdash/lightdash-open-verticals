{{ config(tags=['freshness']) }}
-- Ofsted publishes a snapshot each month, as at the last day of a month and about two weeks after
-- it, so just before a release the newest snapshot is about 40 days old. The rows carry no snapshot
-- date, so this reads the "as at" date the loader recorded as the edition (`2026-10-31`). Fails at
-- 75 days, about a month late.
select max(safe.parse_date('%Y-%m-%d', edition)) as newest_snapshot
from {{ ref('stg_load_log') }}
where table_name = 'ofsted_inspections' and status = 'success'
having max(safe.parse_date('%Y-%m-%d', edition)) is null
    or date_diff(current_date(), max(safe.parse_date('%Y-%m-%d', edition)), day) > 75
