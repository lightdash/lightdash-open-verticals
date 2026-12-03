-- One row per US state and the District of Columbia. The hub that joins electricity sales (EIA) and the largest AI data
-- centres (Epoch AI) on the state in the semantic layer.
select
    state_code,
    state as us_state
from {{ ref('us_states') }}
