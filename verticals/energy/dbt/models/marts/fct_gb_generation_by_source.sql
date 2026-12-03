-- Great Britain's electricity by day in UK time and source, in gigawatt hours. Wind includes the small wind farms
-- connected to local networks, which NESO estimates. Storage is batteries and pumped hydro giving power back.
with half_hours as (
    select uk_date as day, source, mw
    from {{ ref('stg_neso_generation_mix') }}
    unpivot (mw for source in (gas_mw, coal_mw, nuclear_mw, wind_mw, solar_mw, hydro_mw, biomass_mw, imports_mw, storage_mw, other_mw))
)

select
    day,
    initcap(replace(source, '_mw', '')) as source,
    case replace(source, '_mw', '')
        when 'gas' then 1 when 'coal' then 2 when 'nuclear' then 3 when 'wind' then 4 when 'solar' then 5
        when 'hydro' then 6 when 'biomass' then 7 when 'imports' then 8 when 'storage' then 9 else 10
    end as source_order,
    case
        when source in ('gas_mw', 'coal_mw') then 'Fossil'
        when source in ('imports_mw', 'storage_mw', 'other_mw') then 'Imports, storage and other'
        else 'Low carbon'
    end as source_group,
    sum(mw) / 2000 as gwh
from half_hours
group by 1, 2, 3, 4
