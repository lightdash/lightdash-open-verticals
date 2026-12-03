-- One row per weapon as the kills name it, with its price, kill reward and handling from the game's weapon file.
-- Joins kills to what the weapon cost and what each kill with it paid, in the semantic layer. Every knife skin is
-- "Knife" and shares the knife's figures.
select
    weapons.weapon_name,
    any_value(weapons.weapon_type) as weapon_type,
    any_value(stats.price_usd) as price_usd,
    any_value(stats.kill_award_usd) as kill_award_usd,
    any_value(stats.damage) as damage,
    any_value(stats.armour_penetration) as armour_penetration,
    any_value(stats.clip_size) as clip_size,
    any_value(stats.bullets_per_shot) as bullets_per_shot,
    any_value(stats.shots_per_second) as shots_per_second,
    any_value(stats.max_speed) as max_speed,
    any_value(stats.range_modifier) as range_modifier,
    any_value(stats.is_full_auto) as is_full_auto,
    case
        when any_value(stats.price_usd) is null or any_value(stats.price_usd) = 0 then 'Free'
        when any_value(stats.price_usd) < 1000 then 'Under $1,000'
        when any_value(stats.price_usd) < 2000 then '$1,000 to $1,999'
        when any_value(stats.price_usd) < 3000 then '$2,000 to $2,999'
        else '$3,000 or more'
    end as price_band
from {{ ref('weapons') }} weapons
left join {{ ref('stg_weapon_stats') }} stats using (weapon_code)
group by weapons.weapon_name
