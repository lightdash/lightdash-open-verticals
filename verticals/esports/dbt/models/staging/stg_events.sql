-- Game events as published. Sides are not on events; models add them from the player's state in that round.
select
    * except (hitgroup, site),
    nullif(hitgroup, '') as hitgroup,
    replace(site, 'Bombsite', '') as site
from {{ source('raw', 'cs_events') }}
