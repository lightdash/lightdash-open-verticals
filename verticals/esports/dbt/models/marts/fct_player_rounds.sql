-- One row per player per round. Players are numbered 1 to 10 within a match and have no names:
-- "Player 3" in one match is not the same person as "Player 3" in another.
with kills as (
    select match_id, round_idx, attacker_number as player_number, count(*) as kills
    from {{ ref('fct_kills') }}
    group by 1, 2, 3
),

deaths as (
    -- Only deaths once the round is under way. Players are reset before some rounds (at the side swap), which
    -- the game records as deaths.
    select events.match_id, events.round_idx, events.player_id, 1 as deaths
    from {{ ref('stg_events') }} events
    join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
    where events.event = 'player_death' and events.tick > rounds.buy_end_tick
    group by 1, 2, 3
),

assists as (
    select events.match_id, events.round_idx, events.assister_id as player_id, count(*) as assists
    from {{ ref('stg_events') }} events
    join {{ ref('int_round_players') }} assister
        on assister.match_id = events.match_id and assister.round_idx = events.round_idx and assister.player_id = events.assister_id
    join {{ ref('int_round_players') }} victim
        on victim.match_id = events.match_id and victim.round_idx = events.round_idx and victim.player_id = events.player_id
    where events.event = 'player_death' and assister.side != victim.side
    group by 1, 2, 3
),

damage_pairs as (
    -- A player has 100 health, so damage to one victim counts up to 100.
    select events.match_id, events.round_idx, events.attacker_id as player_id, events.player_id as victim_id,
        least(sum(events.dmg_health), 100) as damage
    from {{ ref('stg_events') }} events
    join {{ ref('int_round_players') }} attacker
        on attacker.match_id = events.match_id and attacker.round_idx = events.round_idx and attacker.player_id = events.attacker_id
    join {{ ref('int_round_players') }} victim
        on victim.match_id = events.match_id and victim.round_idx = events.round_idx and victim.player_id = events.player_id
    where events.event = 'player_hurt' and attacker.side != victim.side
    group by 1, 2, 3, 4
),

damage as (
    select match_id, round_idx, player_id, sum(damage) as damage
    from damage_pairs
    group by 1, 2, 3
)

select
    players.match_id,
    players.round_idx,
    numbers.round_number,
    players.player_number,
    rounds.map,
    rounds.map_name,
    players.side,
    {{ side_label('players.side') }} as side_label,
    players.team,
    coalesce(kills.kills, 0) as kills,
    coalesce(deaths.deaths, 0) as deaths,
    coalesce(assists.assists, 0) as assists,
    coalesce(damage.damage, 0) as damage,
    players.money_at_start,
    players.money_left,
    players.had_primary_weapon,
    players.survived,
    players.side = rounds.winner_side as won_round
from {{ ref('int_round_players') }} players
join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
join {{ ref('int_round_numbers') }} numbers
    on numbers.match_id = players.match_id and numbers.round_idx = players.round_idx
left join kills
    on kills.match_id = players.match_id and kills.round_idx = players.round_idx and kills.player_number = players.player_number
left join deaths
    on deaths.match_id = players.match_id and deaths.round_idx = players.round_idx and deaths.player_id = players.player_id
left join assists
    on assists.match_id = players.match_id and assists.round_idx = players.round_idx and assists.player_id = players.player_id
left join damage
    on damage.match_id = players.match_id and damage.round_idx = players.round_idx and damage.player_id = players.player_id
