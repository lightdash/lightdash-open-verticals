select
    weapon_id,
    weapon_name,
    weapon_type,
    weapon_type in ('SMG', 'Rifle', 'Sniper rifle', 'Shotgun', 'Machine gun') as is_primary_weapon
from {{ ref('weapons') }}
