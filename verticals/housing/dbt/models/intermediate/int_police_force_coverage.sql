-- One row per territorial police force area and month of the data.police.uk window (the months
-- police_force_months covers, 36 in the archive), with whether the force published a street file. A month
-- with no file is not published, never zero crimes. A published month with fewer than half the street rows of
-- the force's median published month is flagged as possibly partial (Greater Manchester, which publishes
-- nothing, has no median and no partial month). British Transport Police is not a force area: whether it
-- published is the same flag on every force's row for the month.
with months as (
    select month
    from unnest(generate_date_array(
        (select min(month) from {{ ref('stg_police_force_months') }}),
        (select max(month) from {{ ref('stg_police_force_months') }}),
        interval 1 month
    )) as month
),

grid as (
    select forces.police_force_area_code, forces.police_force_area_name, forces.force_slug, months.month
    from {{ ref('police_force_areas') }} forces
    cross join months
),

with_files as (
    select grid.*, published.street_rows
    from grid
    left join {{ ref('stg_police_force_months') }} published
        on published.force_slug = grid.force_slug
        and published.month = grid.month
),

with_median as (
    select
        *,
        percentile_cont(street_rows, 0.5) over (partition by police_force_area_code) as median_street_rows
    from with_files
),

transport_police as (
    select month
    from {{ ref('stg_police_force_months') }}
    where force_slug = 'btp'
)

select
    with_median.police_force_area_code,
    with_median.police_force_area_name,
    with_median.force_slug,
    with_median.month,
    with_median.street_rows is not null as is_published,
    with_median.street_rows,
    coalesce(with_median.street_rows < 0.5 * with_median.median_street_rows, false) as is_possibly_partial,
    transport_police.month is not null as is_transport_police_published
from with_median
left join transport_police using (month)
