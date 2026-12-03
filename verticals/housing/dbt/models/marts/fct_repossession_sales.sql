-- HM Land Registry repossession sales, one row per area and month. Regions, England and Wales
-- only: there are no local authorities, so nothing is placed. England is a country total that
-- overlaps its regions: sum one area level at a time.
with placed as (
    {{ place_in_current_authority(ref('stg_hpi_repossessions')) }}
)

{{ sum_into_current_authority(
    'placed',
    keys=['period_start', 'period_type', 'period_label'],
    measures=['sales_volume']
) }}
