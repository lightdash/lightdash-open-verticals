{{ config(tags=['lightdash', 'reads_states']) }}
-- One row per kill: a death caused by a player on the other side. Deaths from the bomb, a fall or a
-- team-mate are not kills. The opening kill is the first kill of its round.
with deaths as (
    select *
    from {{ ref('stg_events') }}
    where event = 'player_death'
        and attacker_id is not null
),

kills as (
    select
        deaths.match_id,
        deaths.round_idx,
        numbers.round_number,
        deaths.tick,
        rounds.map,
        rounds.map_name,
        attacker.player_number as attacker_number,
        attacker.side as attacker_side,
        victim.player_number as victim_number,
        victim.side as victim_side,
        deaths.player_id as victim_id,
        coalesce(weapons.weapon_name, 'Other (such as fire)') as weapon_name,
        coalesce(weapons.weapon_type, 'Other') as weapon_type,
        coalesce(deaths.headshot, false) as headshot,
        coalesce(deaths.through_smoke, false) as through_smoke,
        coalesce(deaths.noscope, false) as noscope,
        coalesce(deaths.attacker_blind, false) as attacker_blind,
        coalesce(deaths.penetrated, 0) > 0 as through_wall,
        deaths.distance_units,
        round(deaths.distance_units * 0.01905, 1) as distance_metres,
        deaths.attacker_x,
        deaths.attacker_y,
        deaths.attacker_z,
        deaths.player_x as victim_x,
        deaths.player_y as victim_y,
        deaths.player_z as victim_z,
        round((deaths.tick - rounds.buy_end_tick) / 64, 1) as seconds_into_round
    from deaths
    join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
    join {{ ref('int_round_numbers') }} numbers
        on numbers.match_id = deaths.match_id and numbers.round_idx = deaths.round_idx
    join {{ ref('int_round_players') }} attacker
        on attacker.match_id = deaths.match_id
        and attacker.round_idx = deaths.round_idx
        and attacker.player_id = deaths.attacker_id
    join {{ ref('int_round_players') }} victim
        on victim.match_id = deaths.match_id
        and victim.round_idx = deaths.round_idx
        and victim.player_id = deaths.player_id
    left join {{ ref('weapons') }} weapons on weapons.weapon_id = deaths.weapon_id
    where attacker.side != victim.side
    qualify row_number() over (partition by deaths.match_id, deaths.round_idx, deaths.player_id order by deaths.tick) = 1
)

select
    kills.* except (victim_id),
    {{ area_name('states.last_place_name') }} as victim_area,
    row_number() over (partition by kills.match_id, kills.round_idx order by kills.tick, kills.victim_number) = 1 as is_opening_kill
from kills
left join {{ ref('stg_states') }} states
    on states.match_id = kills.match_id
    and states.round_idx = kills.round_idx
    and states.player_id = kills.victim_id
    and states.tick = kills.tick
