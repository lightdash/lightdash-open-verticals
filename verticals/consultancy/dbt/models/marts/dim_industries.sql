select naics, industry, short_name, sort_order
from {{ ref('industries') }}
