{{ config(materialized='table') }}
-- Which player each pose belongs to. The pose data numbers players by the game's seat ("slot"), which is not the
-- player number used everywhere else here. The two are matched by position: a slot is the player who stood within
-- 100 units of the pose's first joint most often during the round.
with poses as (
    select
        poses.match_id,
        poses.round_idx,
        poses.player_slot,
        div(poses.tick - rounds.buy_end_tick, 32) as half_second,
        poses.joints[offset(0)] as x,
        poses.joints[offset(1)] as y
    from {{ ref('stg_poses_thin') }} poses
    join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
    where poses.tick between rounds.buy_end_tick and rounds.end_tick
),

votes as (
    select poses.match_id, poses.round_idx, poses.player_slot, positions.player_number, count(*) as times
    from poses
    join {{ ref('fct_player_positions') }} positions
        on positions.match_id = poses.match_id
        and positions.round_idx = poses.round_idx
        and positions.half_second = poses.half_second
        and abs(positions.pos_x - poses.x) < 100
        and abs(positions.pos_y - poses.y) < 100
    where positions.is_alive
    group by 1, 2, 3, 4
)

select match_id, round_idx, player_slot, player_number
from votes
qualify row_number() over (partition by match_id, round_idx, player_slot order by times desc, player_number) = 1
    and row_number() over (partition by match_id, round_idx, player_number order by times desc, player_slot) = 1
