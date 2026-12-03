select naics, fiscal_year, agency_name, agency_code, obligations_usd
from {{ source('raw', 'usaspending_agencies') }}
