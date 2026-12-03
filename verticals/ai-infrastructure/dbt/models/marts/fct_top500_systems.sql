-- One row per system on each TOP500 list from June 2012, with the kind of accelerator (GPU or other co-processor) it uses.
-- Joins the quarter hub on the list's quarter in the semantic layer.
with systems as (
    select * from {{ ref('stg_top500_systems') }}
),

latest as (
    select max(list_date) as list_date from systems
)

select
    format_date('%Y-%m', systems.list_date) || '-' || format('%03d', systems.rank) as system_list_id,
    systems.list_date,
    date_trunc(systems.list_date, quarter) as quarter,
    extract(year from systems.list_date) as year,
    format_date('%B %Y', systems.list_date) as list_label,
    systems.list_date = latest.list_date as is_latest_list,
    systems.rank,
    systems.rank <= 10 as is_top_ten,
    systems.system_id,
    systems.name,
    systems.computer,
    systems.site,
    systems.manufacturer,
    systems.country,
    case
        when systems.country in ('United States', 'China', 'Japan', 'Germany', 'Italy', 'France') then systems.country
        else 'Rest of the world'
    end as country_group,
    systems.continent,
    systems.installed_year,
    systems.segment,
    systems.processor,
    systems.accelerator,
    case
        when systems.accelerator is null then 'No accelerator'
        when upper(systems.accelerator) like '%NVIDIA%' then 'Nvidia'
        when upper(systems.accelerator) like '%AMD%' then 'AMD'
        when upper(systems.accelerator) like '%INTEL%' then 'Intel'
        else 'Other accelerators'
    end as accelerator_maker,
    systems.accelerator is not null as has_accelerator,
    systems.total_cores,
    systems.accelerator_cores,
    systems.rmax_tflops,
    systems.rpeak_tflops,
    systems.power_kw
from systems
cross join latest
