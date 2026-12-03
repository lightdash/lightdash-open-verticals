select
    division,
    holiday_date,
    holiday,
    nullif(notes, '') as notes
from {{ source('raw', 'bank_holidays') }}
