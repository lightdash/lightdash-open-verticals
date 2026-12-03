{{ config(partition_by={'field': 'local_date', 'data_type': 'date', 'granularity': 'month'}) }}
-- Power traded across each of France's borders every half hour. Positive is power coming into France.
select
    g.half_hour_utc, g.local_date, g.local_time, g.local_hour, g.slot, g.is_complete_day, g.is_latest_day,
    border,
    flow_mw
from {{ ref('fct_fr_grid') }} as g
inner join {{ ref('stg_rte_eco2mix_national') }} as n on n.ts = g.half_hour_utc
cross join unnest([
    struct('England' as border, n.flow_england_mw as flow_mw),
    struct('Spain', n.flow_spain_mw),
    struct('Italy', n.flow_italy_mw),
    struct('Switzerland', n.flow_switzerland_mw),
    struct('Germany and Belgium', n.flow_germany_belgium_mw)
])
where flow_mw is not null
