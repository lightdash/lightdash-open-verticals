select naics, month, fiscal_year, obligations_usd
from {{ source('raw', 'usaspending_months') }}
