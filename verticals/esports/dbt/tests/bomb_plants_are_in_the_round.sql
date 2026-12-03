-- A plant counts only while the round is live: after buy time ends and before the round is decided.
select events.match_id, events.round_idx, events.seconds_into_round
from {{ ref('fct_bomb_events') }} events
join {{ ref('fct_rounds') }} rounds using (match_id, round_idx)
where events.bomb_event = 'Planted'
    and (events.seconds_into_round < 0 or events.seconds_into_round > rounds.round_seconds)
