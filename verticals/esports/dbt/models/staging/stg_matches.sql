select
    match_id,
    map,
    case map
        when 'de_dust2' then 'Dust II'
        else initcap(replace(map, 'de_', ''))
    end as map_name,
    num_rounds as rounds_kept,
    split
from {{ source('raw', 'cs_matches') }}
