-- One row per ranked roster in each of Valve's global standings, about monthly since August 2024.
-- A team name can have two rosters ranked at once (an old line-up and a new one); is_top_roster marks the better
-- ranked, which is the one used when a team is followed over time or matched by name.
with standings as (
    select
        *,
        row_number() over (partition by snapshot_date, team_key order by standing) = 1 as is_top_roster
    from {{ ref('stg_valve_standings') }}
),

snapshots as (
    select
        snapshot_date,
        lag(snapshot_date) over (order by snapshot_date) as previous_snapshot_date,
        row_number() over (order by snapshot_date desc) = 1 as is_latest_snapshot
    from (select distinct snapshot_date from standings)
),

top as (
    select standings.*, snapshots.previous_snapshot_date, snapshots.is_latest_snapshot
    from standings
    join snapshots using (snapshot_date)
    where is_top_roster
),

top_with_change as (
    select
        current_row.snapshot_date,
        current_row.team_key,
        previous_row.standing as previous_standing,
        previous_row.roster as previous_roster,
        lead(current_row.standing) over (partition by current_row.team_key order by current_row.snapshot_date) as next_standing
    from top current_row
    left join top previous_row
        on previous_row.team_key = current_row.team_key
        and previous_row.snapshot_date = current_row.previous_snapshot_date
)

select
    concat(cast(standings.snapshot_date as string), '/', standings.details_file) as standing_id,
    standings.snapshot_date,
    snapshots.is_latest_snapshot,
    standings.team_key,
    standings.team_name,
    standings.standing,
    standings.points,
    coalesce(standings.region, 'Unknown') as region,
    standings.roster,
    standings.is_top_roster,
    standings.standing <= 20 as is_top_20,
    change.previous_standing,
    change.previous_standing - standings.standing as places_gained,
    case
        when not standings.is_top_roster then null
        when change.previous_roster is null then null
        else change.previous_roster != standings.roster
    end as roster_changed,
    case
        when change.previous_roster is null or not standings.is_top_roster then null
        when change.previous_roster != standings.roster then 'New line-up'
        else 'Same line-up'
    end as line_up_since_last_month,
    standings.standing - change.next_standing as places_gained_by_next_month
from standings
join snapshots using (snapshot_date)
left join top_with_change change
    on change.team_key = standings.team_key
    and change.snapshot_date = standings.snapshot_date
    and standings.is_top_roster
