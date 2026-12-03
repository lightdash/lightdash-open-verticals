-- One row per grenade thrown, with where the thrower stood.
select
    events.match_id,
    events.round_idx,
    numbers.round_number,
    events.tick,
    events.player_id + 1 as player_number,
    rounds.map,
    rounds.map_name,
    players.side,
    {{ side_label('players.side') }} as side_label,
    case
        when events.weapon_id = 43 then 'Flashbang'
        when events.weapon_id = 44 then 'HE grenade'
        when events.weapon_id = 45 then 'Smoke'
        when events.weapon_id in (46, 48) then 'Fire'
        when events.weapon_id = 47 then 'Decoy'
        else 'Other'
    end as grenade_type,
    events.player_x as thrower_x,
    events.player_y as thrower_y,
    events.player_z as thrower_z,
    round((events.tick - rounds.buy_end_tick) / 64, 1) as seconds_into_round,
    cast(floor(greatest(events.tick - rounds.buy_end_tick, 0) / 640) * 10 as int64) as ten_second_band
from {{ ref('stg_events') }} events
join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
join {{ ref('int_round_numbers') }} numbers
    on numbers.match_id = events.match_id and numbers.round_idx = events.round_idx
join {{ ref('int_round_players') }} players
    on players.match_id = events.match_id
    and players.round_idx = events.round_idx
    and players.player_id = events.player_id
where events.event = 'grenade_thrown'
