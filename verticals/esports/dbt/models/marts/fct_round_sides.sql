-- Two rows per round, one for each side: what the side bought, whether it got the first kill and whether it won.
-- Buy type counts how many of the side's players held a rifle, sniper rifle, SMG, shotgun or machine gun as
-- buy time ended: 0 or 1 is saving, 2 or 3 a partial buy, 4 or 5 a full buy. The first round of each half
-- (score 0-0 or adding up to 12) is a pistol round, when nobody can afford more.
with sides as (
    select
        match_id,
        round_idx,
        side,
        max(team) as team,
        count(*) as players,
        countif(had_primary_weapon) as players_with_primary_weapon,
        sum(money_at_start) as money_at_start,
        sum(money_left) as money_left,
        countif(survived) as players_alive_at_end,
        max(t_score) as t_score,
        max(ct_score) as ct_score
    from {{ ref('int_round_players') }}
    group by 1, 2, 3
),

opening as (
    select match_id, round_idx, attacker_side as side
    from {{ ref('fct_kills') }}
    where is_opening_kill
),

joined as (
    select
        sides.match_id,
        sides.round_idx,
        numbers.round_number,
        rounds.map,
        rounds.map_name,
        sides.side,
        {{ side_label('sides.side') }} as side_label,
        sides.team,
        sides.players,
        sides.players_with_primary_weapon,
        sides.t_score + sides.ct_score >= 24 as is_overtime,
        case
            when sides.t_score + sides.ct_score in (0, 12) then 'Pistol round'
            when sides.players_with_primary_weapon <= 1 then 'Saving (pistols only)'
            when sides.players_with_primary_weapon <= 3 then 'Partial buy'
            else 'Full buy'
        end as buy_type,
        sides.money_at_start,
        sides.money_at_start - sides.money_left as money_spent,
        sides.money_left,
        sides.players_alive_at_end,
        if(sides.side = 'T', sides.t_score, sides.ct_score) as score_before,
        if(sides.side = 'T', sides.ct_score, sides.t_score) as opponent_score_before,
        coalesce(opening.side = sides.side, false) as got_opening_kill,
        opening.side is not null as round_had_a_kill,
        sides.side = rounds.winner_side as won_round,
        rounds.end_reason
    from sides
    join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
    join {{ ref('int_round_numbers') }} numbers
        on numbers.match_id = sides.match_id and numbers.round_idx = sides.round_idx
    left join opening
        on opening.match_id = sides.match_id and opening.round_idx = sides.round_idx
)

select
    joined.*,
    case joined.buy_type
        when 'Pistol round' then 1 when 'Saving (pistols only)' then 2 when 'Partial buy' then 3 else 4
    end as buy_type_order,
    previous.won_round as won_previous_round,
    case previous.won_round when true then 'Won the round before' when false then 'Lost the round before' end as previous_round_result,
    opponent.buy_type as opponent_buy_type
from joined
left join joined previous
    on previous.match_id = joined.match_id
    and previous.team = joined.team
    and previous.round_number = joined.round_number - 1
left join joined opponent
    on opponent.match_id = joined.match_id
    and opponent.round_idx = joined.round_idx
    and opponent.side != joined.side
