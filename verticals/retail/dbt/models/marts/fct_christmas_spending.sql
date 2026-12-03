-- One row per spending series and day from 1 November to 6 January, for every Christmas the Revolut data covers.
-- Each day's figure is ONS's 7-day rolling average for the week ending that day. It is compared with the same
-- series' average day in the October before, which takes out the growth and inflation between years.
with spending as (
    select
        series_group,
        series,
        spend_date,
        value,
        if(extract(month from spend_date) = 1, extract(year from spend_date) - 1, extract(year from spend_date)) as season
    from {{ ref('stg_revolut_spending_values') }}
    where series_group in ('category', 'age')
      and not (series_group = 'age' and series = 'Total')
),

october as (
    select series_group, series, extract(year from spend_date) as season, avg(value) as october_average
    from spending
    where extract(month from spend_date) = 10
    group by 1, 2, 3
),

window_days as (
    select *
    from spending
    where extract(month from spend_date) in (11, 12)
       or (extract(month from spend_date) = 1 and extract(day from spend_date) <= 6)
),

seasons as (
    select
        season,
        date(season, 12, 25) as christmas_day,
        -- Black Friday is the day after the fourth Thursday of November.
        date_add(date(season, 11, 1), interval mod(5 - extract(dayofweek from date(season, 11, 1)) + 7, 7) + 22 day) as black_friday,
        max(spend_date) as last_day
    from window_days
    group by 1
),

newest as (
    select max(spend_date) as newest_day from spending
)

select
    w.series_group,
    case w.series_group
        when 'category' then if(w.series = 'Total', 'All spending', w.series)
        else concat('Aged ', replace(w.series, '+', ' and over'))
    end as series,
    case w.series_group when 'category' then if(w.series = 'Total', 0, 1) else 2 end as series_order,
    w.spend_date,
    w.season,
    cast(w.season as string) as season_label,
    s.christmas_day,
    s.black_friday,
    date_diff(s.christmas_day, w.spend_date, day) as days_to_christmas,
    date_diff(w.spend_date, s.black_friday, day) as days_since_black_friday,
    w.spend_date = s.black_friday as is_black_friday,
    s.last_day >= s.christmas_day as is_complete_season,
    w.season = (select max(season) from seasons) as is_latest_season,
    w.spend_date = n.newest_day as is_newest_day,
    w.value as index_value,
    o.october_average,
    safe_divide(w.value, o.october_average) as against_october
from window_days w
join seasons s using (season)
join october o using (series_group, series, season)
cross join newest n
