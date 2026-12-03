-- One row per roster in each of Valve's global standings, with a team key for joining by team name.
select
    snapshot_date,
    standing,
    points,
    team_name,
    lower(trim(team_name)) as team_key,
    roster,
    nullif(region, '') as region,
    details_file
from {{ source('raw', 'valve_standings') }}
