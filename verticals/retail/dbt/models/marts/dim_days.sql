-- One row per day from 1 January 2020, the start of the card spending data, to the newest day any source reaches.
-- Weather is the average of twelve places, one per footfall region, each weighted equally. The week figures cover the
-- seven days ending on the day, the same seven days as a Revolut 7-day average or an ONS footfall week ending then.
with bounds as (
    select greatest(
        (select max(weather_date) from {{ ref('stg_weather_daily') }}),
        (select max(spend_date) from {{ ref('stg_revolut_spending_values') }}),
        (select max(week_ending) from {{ ref('stg_footfall_values') }})
    ) as last_day
),

days as (
    select day
    from bounds, unnest(generate_date_array(date '2020-01-01', bounds.last_day)) as day
),

uk_weather as (
    select
        weather_date as day,
        avg(mean_temp_c) as mean_temp_c,
        avg(min_temp_c) as min_temp_c,
        avg(rain_mm) as rain_mm,
        avg(snow_cm) as snow_cm,
        avg(sunshine_hours) as sunshine_hours,
        count(*) as places
    from {{ ref('stg_weather_daily') }}
    group by 1
),

holidays as (
    select holiday_date as day, string_agg(holiday, ', ') as holiday
    from {{ ref('stg_bank_holidays') }}
    where division = 'England and Wales'
    group by 1
),

first_listed as (
    select min(holiday_date) as first_holiday from {{ ref('stg_bank_holidays') }} where division = 'England and Wales'
),

joined as (
    select
        d.day,
        {{ christmas_season('d.day') }} as season,
        h.holiday,
        d.day >= f.first_holiday as is_bank_holiday_known,
        w.mean_temp_c,
        w.min_temp_c,
        w.rain_mm,
        w.snow_cm,
        w.sunshine_hours,
        w.places
    from days d
    cross join first_listed f
    left join uk_weather w on w.day = d.day
    left join holidays h on h.day = d.day
),

weeks as (
    select
        *,
        -- A week's weather only when all seven days have it.
        if(count(mean_temp_c) over seven = 7, avg(mean_temp_c) over seven, null) as week_mean_temp_c,
        if(count(rain_mm) over seven = 7, sum(rain_mm) over seven, null) as week_rain_mm,
        if(count(snow_cm) over seven = 7, sum(snow_cm) over seven, null) as week_snow_cm,
        if(count(sunshine_hours) over seven = 7, sum(sunshine_hours) over seven, null) as week_sunshine_hours,
        string_agg(holiday, ', ') over seven as week_bank_holidays
    from joined
    window seven as (order by day rows between 6 preceding and current row)
)

select
    day,
    format_date('%A', day) as day_name,
    extract(dayofweek from day) in (1, 7) as is_weekend,
    date_trunc(day, month) as month_start,
    season,
    cast(season as string) as season_label,
    {{ black_friday('season') }} as black_friday,
    date_diff(date(season, 12, 25), day, day) as days_to_christmas,
    date_diff(day, {{ black_friday('season') }}, day) as days_since_black_friday,
    day between date(season, 11, 1) and date(season + 1, 1, 6) as is_christmas_window,
    holiday as bank_holiday,
    if(is_bank_holiday_known, holiday is not null, null) as is_bank_holiday,
    is_bank_holiday_known,
    week_bank_holidays,
    mean_temp_c,
    min_temp_c,
    rain_mm,
    snow_cm,
    sunshine_hours,
    week_mean_temp_c,
    week_rain_mm,
    week_snow_cm,
    week_sunshine_hours,
    case
        when week_mean_temp_c is null then null
        when week_snow_cm >= 1 then 'Snow'
        when week_mean_temp_c < 2 then 'Freezing'
        when week_rain_mm >= 30 then 'Very wet'
        when week_rain_mm >= 15 then 'Wet'
        else 'Dry or showery'
    end as week_weather,
    case
        when week_mean_temp_c is null then null
        when week_snow_cm >= 1 then 1
        when week_mean_temp_c < 2 then 2
        when week_rain_mm >= 30 then 3
        when week_rain_mm >= 15 then 4
        else 5
    end as week_weather_order
from weeks
