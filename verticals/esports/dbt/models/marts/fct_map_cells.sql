{{ config(tags=['lightdash', 'reads_states']) }}
-- Each map cut into squares seen from above, with how long players of each side stood in each square and how
-- many kills and deaths happened there. A square is 64 game units across, about 1.2 metres. Maps with two
-- floors (Nuke) are drawn as one layer.
with presence as (
    select
        rounds.map,
        states.side,
        cast(floor(states.pos_x / 64) as int64) as cell_x,
        cast(floor(states.pos_y / 64) as int64) as cell_y,
        count(*) / 64 as seconds_spent,
        0 as kills,
        0 as deaths
    from {{ ref('stg_states') }} states
    join {{ ref('int_round_ticks') }} rounds using (match_id, round_idx)
    where states.player_alive
        and states.side is not null
        and states.tick between rounds.buy_end_tick and rounds.end_tick
    group by 1, 2, 3, 4
),

kills as (
    select map, attacker_side as side,
        cast(floor(attacker_x / 64) as int64) as cell_x, cast(floor(attacker_y / 64) as int64) as cell_y,
        0 as seconds_spent, count(*) as kills, 0 as deaths
    from {{ ref('fct_kills') }}
    group by 1, 2, 3, 4
),

deaths as (
    select map, victim_side as side,
        cast(floor(victim_x / 64) as int64) as cell_x, cast(floor(victim_y / 64) as int64) as cell_y,
        0 as seconds_spent, 0 as kills, count(*) as deaths
    from {{ ref('fct_kills') }}
    group by 1, 2, 3, 4
),

combined as (
    select * from presence
    union all select * from kills
    union all select * from deaths
)

select
    combined.map,
    matches.map_name,
    combined.side,
    {{ side_label('combined.side') }} as side_label,
    combined.cell_x,
    combined.cell_y,
    combined.cell_x * 64 + 32 as x,
    combined.cell_y * 64 + 32 as y,
    -- The scatter chart draws one point per x value, so each square gets an x of its own: nudged by under a
    -- tenth of a game unit, which cannot be seen.
    combined.cell_x * 64 + 32 + combined.cell_y * 0.0005 as plot_x,
    round(sum(combined.seconds_spent), 1) as seconds_spent,
    sum(combined.kills) as kills,
    sum(combined.deaths) as deaths
from combined
join (select distinct map, map_name from {{ ref('stg_matches') }}) matches using (map)
where combined.cell_x is not null and combined.cell_y is not null
group by 1, 2, 3, 4, 5, 6
