-- Maps any published local authority code to today's authority by following
-- local_authority_changes to the end of each chain (at most 10 steps). A code already
-- current (in stg_local_authorities) maps to itself. Rolling an abolished code forward
-- is right for every historical period, so fact models do not compare dates. A link
-- whose effective_date is after today is a planned reorganisation that has not happened
-- yet, and is ignored. first_link_date and last_link_date are the effective dates of the
-- first and last link followed, for information only.
--
-- mapping_status: current, mapped (followed links to a current code), split (the
-- chain passes a code that splits into two or more, so it cannot be mapped by code
-- alone) or unmapped (no link and not current, or a chain that ends on a code that
-- is not current).
with recursive current_authorities as (
    select local_authority_code, local_authority_name
    from {{ ref('stg_local_authorities') }}
),

links as (
    {{ links_in_force(ref('stg_local_authority_changes')) }}
),

splitting_codes as (
    select old_code
    from links
    group by 1
    having count(distinct new_code) > 1
),

-- every local-authority-level code in any staged table, plus both ends of every link
published as (
    select old_code as published_code from links
    union distinct
    select new_code from links
    union distinct
    select local_authority_code from current_authorities
    union distinct
    select area_code from {{ ref('stg_ons_rents') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_ons_rent_quartiles') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_ons_affordability') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_ashe_earnings') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_moj_possessions') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_hpi_repossessions') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_voa_council_tax_stock_band') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_voa_council_tax_stock_property_type') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_voa_council_tax_stock_build_period') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_council_tax_levels') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_net_additional_dwellings') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_net_additional_dwellings_components') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_house_building') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_planning_decisions') }} where area_level = 'local_authority'
    union distinct
    select area_code from {{ ref('stg_planning_decisions_by_type') }} where area_level = 'local_authority'
),

walk as (
    select
        published_code,
        published_code as at_code,
        0 as steps,
        cast(null as date) as first_link_date,
        cast(null as date) as last_link_date,
        published_code in (select old_code from splitting_codes) as passed_split,
        published_code in (select local_authority_code from current_authorities) as at_current
    from published
    where published_code is not null

    union all

    select
        walk.published_code,
        links.new_code,
        walk.steps + 1,
        coalesce(walk.first_link_date, links.effective_date),
        links.effective_date,
        walk.passed_split or links.new_code in (select old_code from splitting_codes),
        links.new_code in (select local_authority_code from current_authorities)
    from walk
    join links on links.old_code = walk.at_code
    where walk.steps < 10
      and not walk.at_current
),

summary as (
    select
        published_code,
        logical_or(passed_split) as passed_split,
        max(steps) as longest_chain,
        array_agg(
            if(at_current, struct(at_code as code, steps, first_link_date, last_link_date), null)
            ignore nulls
            order by steps
            limit 1
        )[safe_offset(0)] as reached
    from walk
    group by 1
),

resolved as (
    select
        summary.published_code,
        current_authorities.local_authority_code is not null as is_current,
        summary.passed_split,
        summary.longest_chain,
        summary.reached
    from summary
    left join current_authorities on current_authorities.local_authority_code = summary.published_code
),

outcome as (
    select
        published_code,
        is_current,
        case
            when is_current then published_code
            when not passed_split then reached.code
        end as current_code,
        case
            when is_current then 0
            when not passed_split and reached.code is not null then reached.steps
            else longest_chain
        end as steps,
        case
            when is_current then 'current'
            when passed_split then 'split'
            when reached.code is not null then 'mapped'
            else 'unmapped'
        end as mapping_status,
        if(is_current or passed_split, null, reached.first_link_date) as first_link_date,
        if(is_current or passed_split, null, reached.last_link_date) as last_link_date
    from resolved
)

select
    outcome.published_code,
    outcome.current_code,
    current_authorities.local_authority_name as current_name,
    outcome.steps,
    outcome.is_current,
    outcome.mapping_status,
    outcome.first_link_date,
    outcome.last_link_date
from outcome
left join current_authorities on current_authorities.local_authority_code = outcome.current_code
