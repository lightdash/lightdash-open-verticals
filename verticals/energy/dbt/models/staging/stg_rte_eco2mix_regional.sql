-- One row per region and half hour. Where the checked history and the real-time feed both hold a half hour, the checked figure wins.
select * except (source),
    source = 'consolidated' as is_consolidated
from {{ source('raw', 'rte_eco2mix_regional') }}
qualify row_number() over (partition by ts, region_code order by if(source = 'consolidated', 0, 1)) = 1
