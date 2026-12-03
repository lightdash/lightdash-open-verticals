{{ config(tags=['freshness']) }}
-- Ofcom publishes two releases a year: a spring update with a January snapshot and an annual report,
-- in December, with a July snapshot. Just before the annual report the January snapshot is about 340
-- days old. The rows carry no date, so this reads the snapshot month the loader recorded at the end of
-- the edition (`Connected Nations update: Spring 2026, 202601`). Fails at 400 days, about two months late.
select max(safe.parse_date('%Y%m', regexp_extract(edition, r'(\d{6})$'))) as newest_snapshot
from {{ ref('stg_load_log') }}
where table_name = 'ofcom_broadband_coverage' and status = 'success'
having max(safe.parse_date('%Y%m', regexp_extract(edition, r'(\d{6})$'))) is null
    or date_diff(current_date(), max(safe.parse_date('%Y%m', regexp_extract(edition, r'(\d{6})$'))), day) > 400
