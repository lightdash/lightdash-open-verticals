-- One row per ESTA kill, with the weapon renamed to the names the Counter-Strike 2 kills use.
select
    demo_id,
    round_num,
    tick,
    seconds,
    attacker_team,
    attacker_side,
    victim_side,
    case weapon
        when 'M4A1' then 'M4A1-S'
        when 'HE Grenade' then 'HE grenade'
        when 'Incendiary Grenade' then 'Incendiary grenade'
        when 'Smoke Grenade' then 'Smoke grenade'
        when 'Decoy Grenade' then 'Decoy grenade'
        when 'Zeus x27' then 'Zeus x27'
        when 'C4' then 'Bomb'
        else weapon
    end as weapon_name,
    is_headshot,
    is_first_kill,
    is_wallbang,
    is_through_smoke,
    is_trade,
    distance
from {{ source('raw', 'esta_kills') }}
where attacker_side is not null and attacker_side != victim_side
