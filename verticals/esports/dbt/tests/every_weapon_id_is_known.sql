-- Every weapon id in kills, grenade throws and what players hold must be in the weapons seed. A missing id would
-- lose a kill's weapon name, or make a rifle look like no weapon and turn a full buy into saving.
-- Each row returned is one unknown id.
select distinct events.weapon_id
from {{ ref('stg_events') }} events
left join {{ ref('weapons') }} weapons using (weapon_id)
where events.weapon_id is not null
    and events.event in ('player_death', 'grenade_thrown')
    and weapons.weapon_id is null
union distinct
select distinct held as weapon_id
from {{ ref('int_round_players') }} players, unnest(players.held_weapon_ids) as held
left join {{ ref('weapons') }} weapons on weapons.weapon_id = held
where weapons.weapon_id is null
