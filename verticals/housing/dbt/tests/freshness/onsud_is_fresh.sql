{{ config(tags=['freshness']) }}
-- ONS releases the UPRN Directory every few weeks in principle and irregularly in practice (December
-- 2025, then September 2026: a nine-month gap). The rows carry no date, so this reads the edition
-- month the loader recorded (`September 2026 (Epoch 128)`). Fails 330 days after it.
select max(safe.parse_date('%B %Y', regexp_extract(edition, r'^(\w+ \d{4})'))) as newest_edition
from {{ ref('stg_load_log') }}
where table_name = 'onsud' and status = 'success'
having max(safe.parse_date('%B %Y', regexp_extract(edition, r'^(\w+ \d{4})'))) is null
    or date_diff(current_date(), max(safe.parse_date('%B %Y', regexp_extract(edition, r'^(\w+ \d{4})'))), day) > 330
