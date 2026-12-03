-- One row per match per ranked side, taken from the first standings update that lists it, so no match is counted
-- twice across updates. The ranking in force when it was played is the newest global standings dated before the
-- match: each side's points come from its best-ranked roster of that name then. A match where both sides were
-- ranked appears twice, once from each side; is_favourite picks the side with more points, so filtering on it counts
-- each such match once.
with snapshots as (
    select distinct snapshot_date from {{ ref('stg_valve_standings') }}
),

windows as (
    select snapshot_date, lag(snapshot_date) over (order by snapshot_date) as previous_snapshot_date
    from snapshots
),

matches as (
    select matches.*
    from {{ ref('stg_valve_standings_matches') }} matches
    join windows using (snapshot_date)
    where windows.previous_snapshot_date is null or matches.match_date > windows.previous_snapshot_date
),

ranked as (
    select
        matches.*,
        (select max(s.snapshot_date) from snapshots s where s.snapshot_date < matches.match_date) as ranking_snapshot_date
    from matches
),

top_points as (
    select snapshot_date, team_key, max(points) as points, min(standing) as standing
    from {{ ref('stg_valve_standings') }}
    group by 1, 2
)

select
    concat(cast(ranked.snapshot_date as string), '/', ranked.details_file, '/', cast(ranked.match_id as string)) as match_row_id,
    ranked.match_date,
    ranked.snapshot_date as listed_in_snapshot_date,
    ranked.ranking_snapshot_date,
    ranked.team_key,
    ranked.team_name,
    ranked.opponent_key,
    ranked.opponent as opponent_name,
    ranked.won,
    ranked.roster,
    team_rank.points as team_points_before,
    team_rank.standing as team_standing_before,
    opponent_rank.points as opponent_points_before,
    opponent_rank.standing as opponent_standing_before,
    team_rank.points - opponent_rank.points as points_gap,
    case
        when team_rank.points is null or opponent_rank.points is null then null
        when abs(team_rank.points - opponent_rank.points) < 50 then 'Under 50 points'
        when abs(team_rank.points - opponent_rank.points) < 100 then '50 to 99 points'
        when abs(team_rank.points - opponent_rank.points) < 200 then '100 to 199 points'
        when abs(team_rank.points - opponent_rank.points) < 400 then '200 to 399 points'
        else '400 points or more'
    end as points_gap_band,
    case
        when team_rank.points is null or opponent_rank.points is null then null
        when abs(team_rank.points - opponent_rank.points) < 50 then 1
        when abs(team_rank.points - opponent_rank.points) < 100 then 2
        when abs(team_rank.points - opponent_rank.points) < 200 then 3
        when abs(team_rank.points - opponent_rank.points) < 400 then 4
        else 5
    end as points_gap_band_order,
    coalesce(team_rank.points > opponent_rank.points, false) as is_favourite
from ranked
left join top_points team_rank
    on team_rank.snapshot_date = ranked.ranking_snapshot_date and team_rank.team_key = ranked.team_key
left join top_points opponent_rank
    on opponent_rank.snapshot_date = ranked.ranking_snapshot_date and opponent_rank.team_key = ranked.opponent_key
