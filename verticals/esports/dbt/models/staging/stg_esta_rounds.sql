-- One row per ESTA round. CS:GO matches were first to 16, so halves are 15 rounds and overtime starts at 30.
select
    demo_id,
    round_num,
    t_score,
    ct_score,
    t_team,
    ct_team,
    winning_side,
    case round_end_reason
        when 'TargetBombed' then 'Bomb exploded'
        when 'BombDefused' then 'Bomb defused'
        when 'CTWin' then 'Attackers eliminated'
        when 'TerroristsWin' then 'Defenders eliminated'
        when 'TargetSaved' then 'Time ran out'
        else round_end_reason
    end as end_reason,
    bomb_planted,
    t_equipment_value,
    ct_equipment_value,
    t_players,
    ct_players,
    t_primary_weapons,
    ct_primary_weapons
from {{ source('raw', 'esta_rounds') }}
