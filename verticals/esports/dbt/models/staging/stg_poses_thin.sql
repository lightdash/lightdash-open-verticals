-- Thinned body poses as loaded. `joints` is x, y, z for each joint, in the player model's own joint order.
select
    map,
    match_id,
    round_idx,
    tick,
    player_slot,
    regexp_extract(model, r'/([^/]+)\.vmdl$') as model_name,
    joints
from {{ source('raw', 'cs_poses_thin') }}
where array_length(joints) >= 30
