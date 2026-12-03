select
    match_id,
    cast(round_id as int64) as round_idx,
    duration_seconds
from {{ source('raw', 'cs_rounds') }}
