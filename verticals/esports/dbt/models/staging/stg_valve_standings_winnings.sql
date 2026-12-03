-- One row per prize in each roster's top ten winnings, for every snapshot that lists it.
select
    snapshot_date,
    details_file,
    team_name,
    lower(trim(team_name)) as team_key,
    event_date,
    prize_usd
from {{ source('raw', 'valve_standings_winnings') }}
