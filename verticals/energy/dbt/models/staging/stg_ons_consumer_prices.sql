select series_id, series, month as month_start, index_2015
from {{ source('raw', 'ons_consumer_prices') }}
