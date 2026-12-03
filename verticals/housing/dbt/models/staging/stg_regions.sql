select code as region_code, name as region_name
from {{ source('raw', 'region_names') }}
