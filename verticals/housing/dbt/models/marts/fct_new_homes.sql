-- New homes started and completed by council and calendar quarter, for all four nations, one row
-- per council, quarter and stage.
-- * England: the ministry's house building table 253a (all tenures), placed in today's
--   authorities, 2005 Q1 onwards. Counts are rounded to 10, and the ministry says they undercount
--   against net additional dwellings.
-- * Scotland: Scottish Government new build, all sectors, 1996 Q3 onwards. Its starts add private
--   and council starts to housing association approvals, as the publisher does.
-- * Wales: Welsh Government new house building, all tenures, 1996 Q2 onwards. The publisher has
--   no quarters for April 2020 to March 2022 (collected only as yearly totals then), so 2020 to
--   2022 are never complete years for Wales.
-- * Northern Ireland: Department of Finance building control records, Q2 2015 onwards.
-- Counts add up over councils and quarters. is_complete_year is true where the council's nation
-- has all four quarters of the calendar year.
with unioned as (
    select
        local_authority_code,
        period_start,
        stage,
        sum(value) as dwellings,
        'MHCLG house building (table 253a), all tenures' as source
    from {{ ref('fct_house_building') }}
    where period_type = 'quarter'
      and tenure = 'all'
      and local_authority_code is not null
    group by 1, 2, 3

    union all

    select
        area_code,
        period_start,
        stage,
        dwellings,
        'Scottish Government new build, all sectors'
    from {{ ref('stg_scot_new_build') }}
    where area_level = 'local_authority'
      and sector = 'all'
      and stage in ('starts', 'completions')

    union all

    select
        area_code,
        period_start,
        stage,
        dwellings,
        'Welsh Government new house building, all tenures'
    from {{ ref('stg_wales_new_dwellings') }}
    where area_level = 'local_authority'
      and sector = 'all'

    union all

    select
        area_code,
        period_start,
        stage,
        dwellings,
        'Department of Finance (NI) building control'
    from {{ ref('stg_ni_new_dwellings') }}
),

with_country as (
    select unioned.*, authorities.country
    from unioned
    join {{ ref('dim_local_authority') }} authorities using (local_authority_code)
),

quarters_in_year as (
    select country, extract(year from period_start) as year, count(distinct period_start) as quarters
    from with_country
    group by 1, 2
)

select
    with_country.local_authority_code,
    with_country.country,
    with_country.period_start,
    extract(year from with_country.period_start) as year,
    concat(cast(extract(year from with_country.period_start) as string), '-Q', cast(extract(quarter from with_country.period_start) as string)) as period_label,
    with_country.stage,
    with_country.dwellings,
    with_country.source,
    quarters_in_year.quarters = 4 as is_complete_year,
    -- the key Lightdash uses to keep totals right when this fact is joined beside another
    concat(with_country.local_authority_code, '|', cast(with_country.period_start as string), '|', with_country.stage) as new_homes_id
from with_country
join quarters_in_year
    on quarters_in_year.country = with_country.country
    and quarters_in_year.year = extract(year from with_country.period_start)
