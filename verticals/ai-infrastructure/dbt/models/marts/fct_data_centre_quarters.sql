-- The largest AI data centres at the end of each calendar quarter, from Epoch AI: one row per data centre and
-- quarter, from the quarter of its first observation to the end of 2030. Each row carries the latest observation or
-- plan dated on or before the quarter's last day, so a data centre's figures stay at their last known level once
-- Epoch's timeline ends. Quarters after today are plans. Add rows up within one quarter, never across quarters.
with centres as (
    select * from {{ ref('stg_epoch_data_centers') }}
),

-- The US state of each data centre in the US, from its address: a two letter code before the zip code or at the end,
-- or else a state written out in full. A few addresses give neither and are left as not known.
states as (
    select
        centres.data_centre,
        coalesce(by_code.state, by_name.state) as us_state
    from centres
    left join {{ ref('us_states') }} by_code
        on by_code.state_code = regexp_extract(centres.address, r'[,\s]([A-Z]{2})(?:[,\s]+\d{5}(?:-\d{4})?)?(?:,?\s*USA)?\s*$')
        or by_code.state_code = regexp_extract(centres.address, r'[,\s]([A-Z]{2})[,\s]+\d{5}')
    left join {{ ref('us_states') }} by_name
        on regexp_contains(centres.address, concat(r'\b', by_name.state, r'\b'))
    where centres.country = 'United States'
    qualify row_number() over (partition by centres.data_centre order by by_code.state is null, length(by_name.state) desc) = 1
),

timelines as (
    select * from {{ ref('stg_epoch_data_center_timelines') }}
),

quarters as (
    select timelines.data_centre, quarter
    from (select data_centre, min(observed_on) as first_observed from timelines group by 1) timelines
    cross join unnest(generate_date_array(date_trunc(first_observed, quarter), date '2030-10-01', interval 1 quarter)) as quarter
),

at_quarter_end as (
    select
        quarters.data_centre,
        quarters.quarter,
        timelines.* except (data_centre)
    from quarters
    inner join timelines
        on timelines.data_centre = quarters.data_centre
        and timelines.observed_on <= date_sub(date_add(quarters.quarter, interval 1 quarter), interval 1 day)
    qualify row_number() over (partition by quarters.data_centre, quarters.quarter order by timelines.observed_on desc) = 1
)

select
    concat(at_quarter_end.data_centre, '-', cast(at_quarter_end.quarter as string)) as data_centre_quarter_id,
    at_quarter_end.data_centre,
    at_quarter_end.quarter,
    extract(year from at_quarter_end.quarter) as year,
    at_quarter_end.quarter > current_date() as is_plan,
    at_quarter_end.quarter = date_trunc(current_date(), quarter) as is_current_quarter,
    coalesce(companies.company, centres.owner, 'Not known') as owner,
    -- The seven owners with the most power built or planned; the rest together, so a chart by owner stays readable.
    case
        when coalesce(companies.company, centres.owner) in ('Oracle', 'Meta', 'Alphabet', 'Microsoft', 'Amazon', 'SpaceXAI', 'CoreWeave')
            then coalesce(companies.company, centres.owner)
        else 'Everyone else'
    end as owner_group,
    centres.owner_confidence,
    companies.ticker,
    centres.users,
    coalesce(centres.country, 'Not known') as country,
    case when centres.country = 'United States' then coalesce(states.us_state, 'Not known') end as us_state,
    centres.address,
    locations.latitude,
    locations.longitude,
    locations.located_by,
    at_quarter_end.observed_on as figures_as_of,
    at_quarter_end.construction_status,
    at_quarter_end.buildings_operational,
    at_quarter_end.power_mw > 0 as is_running,
    at_quarter_end.it_power_mw,
    at_quarter_end.power_mw,
    at_quarter_end.h100_equivalents,
    at_quarter_end.capital_cost_usd,
    at_quarter_end.compute_cost_usd,
    at_quarter_end.construction_cost_usd,
    at_quarter_end.annual_operating_cost_usd,
    at_quarter_end.water_use_mgd
from at_quarter_end
inner join centres using (data_centre)
left join states using (data_centre)
left join {{ ref('data_centre_locations') }} locations using (data_centre)
left join {{ ref('companies') }} companies on centres.owner = companies.epoch_short_name
