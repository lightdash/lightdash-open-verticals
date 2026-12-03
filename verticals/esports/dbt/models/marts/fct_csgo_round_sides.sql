-- Two rows per ESTA round (CS:GO, 2021 and 2022), one for each side, with buy type worked out exactly as for the
-- Counter-Strike 2 rounds: how many of the side's players held a rifle, sniper rifle, SMG, shotgun or machine gun as
-- buy time ended (0 or 1 saving, 2 or 3 partial, 4 or 5 full). CS:GO matches were first to 16, so the pistol rounds
-- are the first of each half (score 0-0 or adding up to 15) and overtime starts after 30 rounds.
with sides as (
    select
        rounds.demo_id, rounds.round_num, 'T' as side, rounds.t_team as team_name, rounds.t_primary_weapons as primary_weapons,
        rounds.t_equipment_value as equipment_value, rounds.t_score as score_before, rounds.ct_score as opponent_score_before,
        rounds.winning_side = 'T' as won_round, rounds.end_reason, rounds.bomb_planted
    from {{ ref('stg_esta_rounds') }} rounds
    union all
    select
        rounds.demo_id, rounds.round_num, 'CT', rounds.ct_team, rounds.ct_primary_weapons,
        rounds.ct_equipment_value, rounds.ct_score, rounds.t_score,
        rounds.winning_side = 'CT', rounds.end_reason, rounds.bomb_planted
    from {{ ref('stg_esta_rounds') }} rounds
),

typed as (
    select
        sides.*,
        case
            when sides.score_before + sides.opponent_score_before in (0, 15) then 'Pistol round'
            when sides.primary_weapons <= 1 then 'Saving (pistols only)'
            when sides.primary_weapons <= 3 then 'Partial buy'
            else 'Full buy'
        end as buy_type
    from sides
)

select
    concat(typed.demo_id, '/', cast(typed.round_num as string), '/', typed.side) as side_round_id,
    typed.demo_id,
    typed.round_num,
    matches.map,
    matches.map_name,
    matches.competition_name,
    matches.match_date,
    matches.is_lan,
    typed.side,
    {{ side_label('typed.side') }} as side_label,
    typed.team_name,
    lower(trim(typed.team_name)) as team_key,
    typed.score_before + typed.opponent_score_before >= 30 as is_overtime,
    typed.buy_type,
    case typed.buy_type
        when 'Pistol round' then 1 when 'Saving (pistols only)' then 2 when 'Partial buy' then 3 else 4
    end as buy_type_order,
    opponent.buy_type as opponent_buy_type,
    typed.equipment_value,
    typed.won_round,
    typed.end_reason,
    typed.bomb_planted
from typed
join {{ ref('stg_esta_matches') }} matches using (demo_id)
join typed opponent
    on opponent.demo_id = typed.demo_id and opponent.round_num = typed.round_num and opponent.side != typed.side
