{{ config(materialized='table') }}
-- One row per kept round: when buy time ended, when the round was decided, who won and how.
-- Seconds into a round are counted from the end of buy time, when players can first move.
with ends as (
    -- A few rounds carry a second, empty round_end event; the real one names the winner.
    select
        match_id,
        round_idx,
        max(tick) as end_tick,
        max(winner) as winner_side,
        max(reason) as raw_reason
    from {{ ref('stg_events') }}
    where event = 'round_end' and winner is not null
    group by 1, 2
),

marks as (
    select
        ends.match_id,
        ends.round_idx,
        ends.end_tick,
        ends.winner_side,
        ends.raw_reason,
        max(events.tick) as buy_end_tick
    from ends
    join {{ ref('stg_events') }} events
        on events.match_id = ends.match_id
        and events.round_idx = ends.round_idx
        and events.event = 'round_freeze_end'
        and events.tick < ends.end_tick
    group by 1, 2, 3, 4, 5
)

select
    rounds.match_id,
    matches.map,
    matches.map_name,
    rounds.round_idx,
    marks.buy_end_tick,
    marks.end_tick,
    marks.winner_side,
    case marks.raw_reason
        when 't_killed' then 'Attackers eliminated'
        when 'ct_killed' then 'Defenders eliminated'
        when 'bomb_exploded' then 'Bomb exploded'
        when 'bomb_defused' then 'Bomb defused'
        when 'time_ran_out' then 'Time ran out'
        else coalesce(initcap(replace(marks.raw_reason, '_', ' ')), 'Unknown')
    end as end_reason
from {{ ref('stg_rounds') }} rounds
join {{ ref('stg_matches') }} matches using (match_id)
join marks using (match_id, round_idx)
