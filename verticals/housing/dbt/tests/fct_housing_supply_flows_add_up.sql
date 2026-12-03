-- From 2012-13 (when table 123 starts), new build + conversions + change of use + other gains and
-- losses - demolitions (+ the Census 2021 adjustment) should equal net additional dwellings.
-- Over the placed authorities the two can differ only by what the unplaced local authority rows
-- hold (an authority published under a split code in one table and a placed code in the other):
-- the placed gap and the unplaced gap must cancel. England's own row must add up exactly.
with rows_ as (
    select
        period_label,
        area_level,
        local_authority_code,
        coalesce(new_build_completions, 0) + coalesce(net_conversions, 0) + coalesce(net_change_of_use, 0)
            + coalesce(net_other_gains_and_losses, 0) - coalesce(demolitions, 0) + coalesce(adjustment_to_census_2021, 0)
            - coalesce(net_additional_dwellings, 0) as gap
    from {{ ref('fct_housing_supply') }}
    where period_start >= '2012-04-01'
),

by_year as (
    select
        period_label,
        sum(if(local_authority_code is not null, gap, 0)) as placed_gap,
        sum(if(local_authority_code is null and area_level = 'local_authority', gap, 0)) as unplaced_gap,
        sum(if(area_level = 'country', gap, 0)) as england_gap,
        countif(local_authority_code is not null) as placed_rows
    from rows_
    group by 1
)

select *
from by_year
where abs(placed_gap + unplaced_gap) > 0.01
   or abs(england_gap) > 0.01
   or placed_rows = 0

union all

select 'no years from 2012-13', null, null, null, null
from (select 1)
where not exists (select 1 from by_year)
