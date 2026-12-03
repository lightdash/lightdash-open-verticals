{{ config(tags=['freshness']) }}
-- The Valuation Office publishes each September a snapshot at 31 March, so just before a release
-- the newest snapshot is about 545 days old. Fails at 600 days. The table has no date column, so
-- this reads the snapshot year the loader recorded as the edition, such as "2026, 2026-09-24".
select max(date(safe_cast(left(edition, 4) as int64), 3, 31)) as newest_snapshot
from {{ ref('stg_load_log') }}
where table_name = 'voa_council_tax_stock_property_type' and status = 'success'
having max(date(safe_cast(left(edition, 4) as int64), 3, 31)) is null
    or date_diff(current_date(), max(date(safe_cast(left(edition, 4) as int64), 3, 31)), day) > 600
