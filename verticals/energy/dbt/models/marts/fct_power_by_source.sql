-- One row per country (or Ember region), month and source of electricity, in terawatt hours, from Ember. Only the
-- fuels themselves, not Ember's totals and groups, so the rows add up to total generation. Every country and month
-- has all nine sources, with 0 where Ember has none, so charts that split by source meet the sources in one order.
with window_end as (
    select max(month_start) as month_start
    from {{ ref('stg_ember_generation_monthly') }}
    where country_code = 'GBR' and source = 'Total generation'
),

sources as (
    select source, source_order
    from unnest([
        struct('Coal' as source, 1 as source_order), ('Gas', 2), ('Other fossil', 3), ('Nuclear', 4), ('Hydro', 5),
        ('Wind', 6), ('Solar', 7), ('Bioenergy', 8), ('Other renewables', 9)
    ])
),

country_months as (
    select distinct country_code, month_start
    from {{ ref('stg_ember_generation_monthly') }}
    where source = 'Total generation'
),

figures as (
    select country_code, month_start, source, generation_twh, emissions_mtco2e
    from {{ ref('stg_ember_generation_monthly') }}
    where not is_aggregate and generation_twh is not null
)

select
    cm.country_code,
    cm.month_start,
    sources.source,
    sources.source_order,
    if(sources.source in ('Coal', 'Gas', 'Other fossil'), 'Fossil', 'Clean') as source_group,
    coalesce(figures.generation_twh, 0) as generation_twh,
    coalesce(figures.emissions_mtco2e, 0) as emissions_mtco2e,
    cm.month_start between date_sub(window_end.month_start, interval 11 month) and window_end.month_start as is_in_latest_12_months
from country_months cm
cross join sources
cross join window_end
left join figures
    on figures.country_code = cm.country_code and figures.month_start = cm.month_start and figures.source = sources.source
