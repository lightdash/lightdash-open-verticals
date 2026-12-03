-- One row per Counter-Strike 2 weapon code, from the game's own weapon file. Handling figures are kept only for guns:
-- the game gives grenades and knives placeholder values for them.
select
    stats.weapon_code,
    stats.price_usd,
    stats.kill_award_usd,
    if(is_gun, stats.damage, null) as damage,
    if(is_gun, stats.armour_penetration, null) as armour_penetration,
    if(is_gun, stats.clip_size, null) as clip_size,
    if(is_gun, stats.bullets_per_shot, null) as bullets_per_shot,
    if(is_gun, round(1 / stats.seconds_between_shots, 1), null) as shots_per_second,
    if(is_gun, stats.max_speed, null) as max_speed,
    if(is_gun, stats.range_modifier, null) as range_modifier,
    if(is_gun, stats.is_full_auto, null) as is_full_auto
from {{ source('raw', 'cs2_weapon_stats') }} stats
left join (
    select weapon_code, weapon_type in ('Pistol', 'SMG', 'Rifle', 'Sniper rifle', 'Shotgun', 'Machine gun') as is_gun
    from {{ ref('weapons') }}
    qualify row_number() over (partition by weapon_code order by weapon_id) = 1
) kinds using (weapon_code)
