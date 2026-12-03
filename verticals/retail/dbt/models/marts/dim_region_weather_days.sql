-- One row per footfall region and day: the weather in that region's largest city, and over the seven days ending then.
select
    region,
    place,
    weather_date,
    mean_temp_c,
    rain_mm,
    snow_cm,
    sunshine_hours,
    if(count(mean_temp_c) over seven = 7, avg(mean_temp_c) over seven, null) as week_mean_temp_c,
    if(count(rain_mm) over seven = 7, sum(rain_mm) over seven, null) as week_rain_mm,
    if(count(snow_cm) over seven = 7, sum(snow_cm) over seven, null) as week_snow_cm,
    if(count(sunshine_hours) over seven = 7, sum(sunshine_hours) over seven, null) as week_sunshine_hours
from {{ ref('stg_weather_daily') }}
window seven as (partition by region order by weather_date rows between 6 preceding and current row)
