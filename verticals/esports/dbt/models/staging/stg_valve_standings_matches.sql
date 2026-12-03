-- One row per match in each roster's details file, for every snapshot that lists it.
select
    snapshot_date,
    details_file,
    team_name,
    lower(trim(team_name)) as team_key,
    match_id,
    match_date,
    opponent,
    lower(trim(opponent)) as opponent_key,
    result = 'W' as won,
    h2h_adjustment,
    lan_win is not null as counted_as_lan_win,
    roster
from {{ source('raw', 'valve_standings_matches') }}
