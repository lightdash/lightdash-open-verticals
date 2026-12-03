{{ config(severity='warn') }}
-- The force areas and runs of months with no data.police.uk street file, and the months British Transport
-- Police did not publish, one row per run. Warns so the list shows in the build output; the README lists them.
with unpublished as (
    select police_force_area_name as force, month
    from {{ ref('int_police_force_coverage') }}
    where not is_published

    union all

    select distinct 'British Transport Police' as force, month
    from {{ ref('int_police_force_coverage') }}
    where not is_transport_police_published
),

runs as (
    select
        force,
        month,
        date_diff(month, date '2000-01-01', month) - row_number() over (partition by force order by month) as run_key
    from unpublished
)

select
    force,
    format_date('%Y-%m', min(month)) as first_month,
    format_date('%Y-%m', max(month)) as last_month,
    count(*) as months
from runs
group by force, run_key
