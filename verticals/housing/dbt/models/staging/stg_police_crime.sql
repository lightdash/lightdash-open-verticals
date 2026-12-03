-- Street-level crime and anti-social behaviour from data.police.uk, counted by month, force, 2021
-- neighbourhood and crime type. lsoa_code is where the anonymised map point falls, not the force's own
-- area, and is empty where the crime could not be placed; those rows are kept so totals reconcile. A
-- force and month with no street file has no rows: that is "not published", never zero (see
-- stg_police_force_months).
select
    month,
    month as period_start,
    'month' as period_type,
    format_date('%Y-%m', month) as period_label,
    force_slug,
    lsoa_code,
    crime_type,
    crimes
from {{ source('raw', 'police_crime') }}
