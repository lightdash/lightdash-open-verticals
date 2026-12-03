{{ config(materialized='table', tags=['reads_states']) }}
-- One row per player per round: their side, their money before buying, what they held and the money they had left as buy time ended,
-- and whether they were alive when the round was decided.
with primary_weapons as (
    select array_agg(weapon_id) as ids
    from {{ ref('weapons') }}
    where weapon_type in ('SMG', 'Rifle', 'Sniper rifle', 'Shotgun', 'Machine gun')
),

per_player as (
    select
        states.match_id,
        states.round_idx,
        states.player_id,
        -- What the player held and had left at the first reading from the end of buy time on.
        array_agg(
            struct(states.side, states.balance, states.inventory_ids, states.t_score, states.ct_score)
            order by if(states.tick >= rounds.buy_end_tick, 0, 1), states.tick limit 1
        )[offset(0)] as first_state,
        array_agg(states.balance order by states.tick limit 1)[offset(0)] as money_at_start,
        logical_or(if(states.tick = rounds.end_tick, states.player_alive, null)) as alive_at_end
    from {{ ref('stg_states') }} states
    join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
    where states.tick <= rounds.end_tick
    group by 1, 2, 3
),

anchors as (
    -- Teams have no names. "Team A" is whichever team holds the match's lowest-numbered player.
    select match_id, min(player_id) as anchor_player_id
    from per_player
    group by 1
),

anchor_sides as (
    select per_player.match_id, per_player.round_idx, per_player.first_state.side as anchor_side
    from per_player
    join anchors
        on anchors.match_id = per_player.match_id
        and anchors.anchor_player_id = per_player.player_id
)

select
    per_player.match_id,
    per_player.round_idx,
    per_player.player_id,
    per_player.player_id + 1 as player_number,
    per_player.first_state.side as side,
    case
        when anchor_sides.anchor_side is null then null
        when per_player.first_state.side = anchor_sides.anchor_side then 'Team A'
        else 'Team B'
    end as team,
    per_player.money_at_start,
    per_player.first_state.balance as money_left,
    per_player.first_state.t_score as t_score,
    per_player.first_state.ct_score as ct_score,
    per_player.first_state.inventory_ids as held_weapon_ids,
    exists(
        select 1 from unnest(per_player.first_state.inventory_ids) as held
        where held in unnest(primary_weapons.ids)
    ) as had_primary_weapon,
    coalesce(per_player.alive_at_end, false) as survived
from per_player
cross join primary_weapons
left join anchor_sides using (match_id, round_idx)
where per_player.first_state.side is not null
