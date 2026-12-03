-- One row per ESTA match (CS:GO, 2021 and 2022), with the same readable map names as the Counter-Strike 2 matches.
select
    demo_id,
    subset = 'lan' as is_lan,
    competition_name,
    match_date,
    map_name as map,
    case map_name
        when 'de_dust2' then 'Dust II'
        else initcap(replace(map_name, 'de_', ''))
    end as map_name,
    hltv_url
from {{ source('raw', 'esta_matches') }}
