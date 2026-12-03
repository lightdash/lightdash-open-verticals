select
    place,
    region,
    weather_date,
    mean_temp_c,
    min_temp_c,
    max_temp_c,
    rain_mm,
    snow_cm,
    sunshine_hours
from {{ source('raw', 'weather_daily') }}
