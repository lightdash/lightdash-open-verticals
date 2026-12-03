select code as area_code, name as area_name, 'LSOA' as area_level
from {{ source('raw', 'lsoa_names') }}
union all
select code, name, 'MSOA'
from {{ source('raw', 'msoa_names') }}
