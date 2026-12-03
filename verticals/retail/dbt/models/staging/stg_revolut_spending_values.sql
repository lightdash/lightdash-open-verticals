select
    series_group,
    series,
    spend_date,
    value
from {{ source('raw', 'revolut_spending_values') }}
