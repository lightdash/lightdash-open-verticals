-- One row per 2021 neighbourhood with a placed stop, counting one NaPTAN stop type per kind of place. A station
-- appears in NaPTAN as several stop points (entrances, the interchange area, platforms), so only the code for the
-- place itself is counted: RLY for a railway station, MET for an underground, metro or tram station, FER for a
-- ferry terminal, GAT for an airport, TXR for the head of a taxi rank. Buses count on-street stops (BCT). Bus
-- station bays and entrances are not counted: only 24 active bus stations carry their own area code (BST), so
-- a bus station count would be mostly missing. Stop type meanings: loaders/sources/naptan.py.
{%- set counts = {
    'bus_stops_count': 'BCT',
    'rail_stations_count': 'RLY',
    'metro_and_tram_stops_count': 'MET',
    'ferry_terminals_count': 'FER',
    'airports_count': 'GAT',
    'taxi_ranks_count': 'TXR',
} %}
select
    lsoa_code,
{%- for column, stop_type in counts.items() %}
    countif(stop_type = '{{ stop_type }}') as {{ column }}{{ ',' if not loop.last }}
{%- endfor %}
from {{ ref('int_stop_neighbourhood') }}
where placement_status = 'placed'
group by 1
