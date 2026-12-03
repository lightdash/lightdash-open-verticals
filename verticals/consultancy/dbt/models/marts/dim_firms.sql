select firm_key, firm, ticker, kind, sort_order, ticker is not null as is_listed
from {{ ref('firms') }}
