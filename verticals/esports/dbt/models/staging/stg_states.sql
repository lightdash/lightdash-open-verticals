-- Player states as published, 64 a second. A view, so models that read it should filter on match and round.
select
    *,
    {{ side_name('team_num') }} as side,
    player_id + 1 as player_number
from {{ source('raw', 'cs_states') }}
