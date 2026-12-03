-- One row per force and month with a data.police.uk street file, with its data row count. A force and
-- month with no row did not publish: Greater Manchester publishes nothing, and other forces have gaps.
select
    month,
    month as period_start,
    'month' as period_type,
    format_date('%Y-%m', month) as period_label,
    force_slug,
    street_rows
from {{ source('raw', 'police_force_months') }}
