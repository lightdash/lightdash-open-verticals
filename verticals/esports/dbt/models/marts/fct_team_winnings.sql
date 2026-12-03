-- One row per prize in a roster's top ten winnings in the six months before each standings update. Valve lists only
-- each roster's ten best prizes, so totals are a floor, not everything a team won. Filter on is_latest_snapshot for
-- the latest six months.
select
    concat(cast(winnings.snapshot_date as string), '/', winnings.details_file, '/', cast(row_number() over (
        partition by winnings.snapshot_date, winnings.details_file order by winnings.event_date, winnings.prize_usd
    ) as string)) as winning_id,
    winnings.snapshot_date,
    winnings.snapshot_date = max(winnings.snapshot_date) over () as is_latest_snapshot,
    winnings.team_key,
    winnings.team_name,
    winnings.event_date,
    winnings.prize_usd
from {{ ref('stg_valve_standings_winnings') }} winnings
