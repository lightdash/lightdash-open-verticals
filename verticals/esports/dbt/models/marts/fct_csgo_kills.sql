-- One row per kill in ESTA (CS:GO, 2021 and 2022), with weapon names matched to the Counter-Strike 2 kills.
select
    concat(kills.demo_id, '/', cast(kills.round_num as string), '/', cast(row_number() over (
        partition by kills.demo_id, kills.round_num order by kills.tick, kills.weapon_name, kills.distance
    ) as string)) as kill_id,
    kills.demo_id,
    kills.round_num,
    matches.map,
    matches.map_name,
    matches.match_date,
    kills.seconds,
    kills.attacker_side,
    kills.attacker_team as attacker_team_name,
    lower(trim(kills.attacker_team)) as attacker_team_key,
    kills.weapon_name,
    kills.is_headshot,
    kills.is_first_kill,
    kills.is_wallbang,
    kills.is_through_smoke,
    kills.is_trade,
    kills.distance
from {{ ref('stg_esta_kills') }} kills
join {{ ref('stg_esta_matches') }} matches using (demo_id)
