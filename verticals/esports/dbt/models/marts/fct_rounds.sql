-- One row per round the dataset kept. A match can have rounds missing, because the dataset's author kept
-- only rounds where all ten players' recordings passed checks.
with sides as (
    select
        match_id,
        round_idx,
        max(if(side = 'T', buy_type, null)) as t_buy_type,
        max(if(side = 'CT', buy_type, null)) as ct_buy_type,
        max(if(side = 'T', money_left, null)) as t_money_left,
        max(if(side = 'CT', money_left, null)) as ct_money_left,
        max(if(side = 'T', players_alive_at_end, null)) as t_alive_at_end,
        max(if(side = 'CT', players_alive_at_end, null)) as ct_alive_at_end,
        max(if(got_opening_kill, side, null)) as opening_kill_side,
        max(if(won_round, team, null)) as winner_team,
        max(if(won_previous_round is not null, if(won_previous_round = won_round, team, if(team = 'Team A', 'Team B', 'Team A')), null)) as previous_round_winner_team,
        logical_or(is_overtime) as is_overtime
    from {{ ref('fct_round_sides') }}
    group by 1, 2
),

plants as (
    select match_id, round_idx, site, seconds_into_round
    from {{ ref('fct_bomb_events') }}
    where bomb_event = 'Planted'
    qualify row_number() over (partition by match_id, round_idx order by tick) = 1
)

select
    rounds.match_id,
    rounds.round_idx,
    numbers.round_number,
    rounds.map,
    rounds.map_name,
    rounds.winner_side,
    {{ side_label('rounds.winner_side') }} as winner_side_label,
    sides.winner_team,
    rounds.end_reason,
    round((rounds.end_tick - rounds.buy_end_tick) / 64, 1) as round_seconds,
    cast(floor((rounds.end_tick - rounds.buy_end_tick) / 640) * 10 as int64) as round_seconds_band,
    plants.site is not null as bomb_planted,
    plants.site as bomb_site,
    plants.seconds_into_round as bomb_planted_at_seconds,
    sides.t_buy_type,
    sides.ct_buy_type,
    sides.t_money_left,
    sides.ct_money_left,
    sides.t_alive_at_end,
    sides.ct_alive_at_end,
    sides.opening_kill_side,
    sides.opening_kill_side = rounds.winner_side as opening_kill_side_won,
    coalesce(sides.is_overtime, false) as is_overtime,
    sides.previous_round_winner_team
from {{ ref('int_round_ticks') }} rounds
left join sides using (match_id, round_idx)
left join plants using (match_id, round_idx)
join {{ ref('int_round_numbers') }} numbers
    on numbers.match_id = rounds.match_id and numbers.round_idx = rounds.round_idx
