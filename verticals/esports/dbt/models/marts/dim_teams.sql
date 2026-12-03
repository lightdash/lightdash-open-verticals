-- One row per team name in Valve's standings or ESTA, keyed on the lower-cased name. The hub that joins rankings,
-- matches, prize money and CS:GO rounds by team. Names are matched as written: a team that renamed itself is two teams.
with names as (
    select team_key, team_name, snapshot_date as seen_on from {{ ref('stg_valve_standings') }}
    union all
    select lower(trim(t_team)), t_team, matches.match_date
    from {{ ref('stg_esta_rounds') }} join {{ ref('stg_esta_matches') }} matches using (demo_id)
    union all
    select lower(trim(ct_team)), ct_team, matches.match_date
    from {{ ref('stg_esta_rounds') }} join {{ ref('stg_esta_matches') }} matches using (demo_id)
),

latest as (
    select team_key, standing, points, region
    from {{ ref('fct_team_standings') }}
    where is_latest_snapshot and is_top_roster
),

ever as (
    select team_key, min(standing) as best_standing, min(snapshot_date) as first_ranked_on
    from {{ ref('stg_valve_standings') }}
    group by 1
),

csgo as (
    select team_key, count(distinct demo_id) as csgo_matches
    from {{ ref('fct_csgo_round_sides') }}
    group by 1
)

select
    names.team_key,
    array_agg(names.team_name order by names.seen_on desc limit 1)[offset(0)] as team_name,
    latest.standing as latest_standing,
    latest.points as latest_points,
    latest.region as latest_region,
    coalesce(latest.standing <= 10, false) as is_latest_top_10,
    ever.best_standing,
    ever.first_ranked_on,
    coalesce(csgo.csgo_matches, 0) as csgo_matches,
    csgo.team_key is not null and ever.team_key is not null as is_in_both_games
from names
left join latest using (team_key)
left join ever using (team_key)
left join csgo using (team_key)
where names.team_key is not null and names.team_key != ''
group by names.team_key, latest.standing, latest.points, latest.region, ever.best_standing, ever.first_ranked_on,
    csgo.csgo_matches, csgo.team_key, ever.team_key
