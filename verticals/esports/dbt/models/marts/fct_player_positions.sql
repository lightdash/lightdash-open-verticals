{{ config(cluster_by=['match_id', 'round_idx'], tags=['lightdash', 'reads_states']) }}
-- Where each player was, twice a second, from the end of buy time to two seconds after the round was decided.
-- Thinned from the full 64-a-second states for the round replay.
select
    states.match_id,
    states.round_idx,
    numbers.round_number,
    states.player_number,
    div(states.tick - rounds.buy_end_tick, 32) as half_second,
    round((states.tick - rounds.buy_end_tick) / 64, 1) as seconds_into_round,
    rounds.map,
    states.side,
    round(states.pos_x) as pos_x,
    round(states.pos_y) as pos_y,
    round(states.pos_z) as pos_z,
    {{ area_name('states.last_place_name') }} as area,
    states.health,
    states.balance as money,
    states.player_alive as is_alive,
    coalesce(weapons.weapon_name, 'None') as weapon_name,
    states.has_bomb,
    round(states.yaw) as yaw
from {{ ref('stg_states') }} states
join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
join {{ ref('int_round_numbers') }} numbers
    on numbers.match_id = states.match_id and numbers.round_idx = states.round_idx
left join {{ ref('weapons') }} weapons on weapons.weapon_id = states.active_weapon_id
where states.tick >= rounds.buy_end_tick
    and states.tick <= rounds.end_tick + 128
    and mod(states.tick - rounds.buy_end_tick, 32) = 0
    and states.side is not null
