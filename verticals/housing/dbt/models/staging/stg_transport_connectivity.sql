-- DfT transport connectivity metric 2025, one score per neighbourhood, journey purpose and mode, from 0
-- to 100 where 100 is the most connected. Data for October to December 2024; experimental statistics.
-- The publisher says scores are relative to other areas and modes should not be compared directly.
select
    lsoa_code,
    purpose,
    mode,
    score
from {{ source('raw', 'transport_connectivity') }}
