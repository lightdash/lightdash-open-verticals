{{ config(cluster_by=['match_id', 'round_idx']) }}
-- Each player's body pose through a round, for the round replay's 3D figures. Only a few matches have poses.
-- A pose is the position of every joint in the player's skeleton: the first joint in full, the rest as whole-number
-- offsets from it, written as text ("dx dy dz dx dy dz ...") so an app can read it in one field.
select
    poses.match_id,
    poses.round_idx,
    numbers.round_number,
    players.player_number,
    div(poses.tick - rounds.buy_end_tick, 16) as quarter_second,
    round((poses.tick - rounds.buy_end_tick) / 64, 2) as seconds_into_round,
    poses.model_name,
    div(array_length(poses.joints), 3) as joint_count,
    poses.joints[offset(0)] as root_x,
    poses.joints[offset(1)] as root_y,
    poses.joints[offset(2)] as root_z,
    array_to_string(array(
        select cast(value - poses.joints[offset(mod(position, 3))] as string)
        from unnest(poses.joints) as value with offset as position
        order by position
    ), ' ') as joints_text,
    'Thinned as loaded: 2 a second' as pose_detail
from {{ ref('stg_poses_thin') }} poses
join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
join {{ ref('int_round_numbers') }} numbers
    on numbers.match_id = poses.match_id and numbers.round_idx = poses.round_idx
join {{ ref('int_pose_players') }} players
    on players.match_id = poses.match_id and players.round_idx = poses.round_idx and players.player_slot = poses.player_slot
where poses.tick between rounds.buy_end_tick and rounds.end_tick + 128
qualify row_number() over (partition by poses.match_id, poses.round_idx, players.player_number, div(poses.tick - rounds.buy_end_tick, 16) order by poses.tick) = 1
