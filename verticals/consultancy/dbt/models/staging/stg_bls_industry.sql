select series_id, naics, measure, month, value, is_preliminary
from {{ source('raw', 'bls_industry') }}
