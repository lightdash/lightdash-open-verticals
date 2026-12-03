-- One row each time the bomb is planted, defused or explodes.
select
    events.match_id,
    events.round_idx,
    numbers.round_number,
    events.tick,
    rounds.map,
    rounds.map_name,
    case events.event
        when 'bomb_planted' then 'Planted'
        when 'bomb_defused' then 'Defused'
        when 'bomb_exploded' then 'Exploded'
    end as bomb_event,
    events.site,
    round((events.tick - rounds.buy_end_tick) / 64, 1) as seconds_into_round
from {{ ref('stg_events') }} events
join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
join {{ ref('int_round_numbers') }} numbers
    on numbers.match_id = events.match_id and numbers.round_idx = events.round_idx
where events.event in ('bomb_planted', 'bomb_defused', 'bomb_exploded')
    -- A plant after the round is decided (the winners planting for money) is not part of the round.
    and (events.event != 'bomb_planted' or events.tick between rounds.buy_end_tick and rounds.end_tick)
