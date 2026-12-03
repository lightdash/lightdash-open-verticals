{{ config(tags=['freshness']) }}
-- The Code History Database is released twice a year. Its rows carry no date that moves with each
-- release (effective dates only change when councils are reorganised), so this reads the release
-- month the loader recorded, such as "June 2026". Fails 270 days after it, about three months late.
select max(safe.parse_date('%B %Y', edition)) as newest_release
from {{ ref('stg_load_log') }}
where table_name = 'local_authority_changes' and status = 'success'
having max(safe.parse_date('%B %Y', edition)) is null
    or date_diff(current_date(), max(safe.parse_date('%B %Y', edition)), day) > 270
