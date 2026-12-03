-- One row per spending series and Christmas: the highest day of the season, and the highest day in Black Friday
-- week and in the week before Christmas. A day's figure is the 7-day rolling average for the week ending that day, so
-- "Black Friday week" is the seven days from Black Friday, whose averages each include it, and "Christmas week" is
-- 18 to 24 December.
with days as (
    select * from {{ ref('fct_christmas_spending') }}
    where is_complete_season
),

ranked as (
    select
        *,
        row_number() over (partition by series, season order by against_october desc) as rank_in_season
    from days
    where spend_date <= christmas_day
)

select
    series_group,
    series,
    any_value(series_order) as series_order,
    season,
    any_value(season_label) as season_label,
    max(if(rank_in_season = 1, spend_date, null)) as peak_day,
    max(if(rank_in_season = 1, against_october, null)) as peak_against_october,
    max(if(rank_in_season = 1,
        case
            when days_since_black_friday between 0 and 6 then 'Black Friday week'
            when days_to_christmas between 1 and 7 then 'Christmas week'
            else 'Another week'
        end, null)) as peak_week,
    max(if(days_since_black_friday between 0 and 6, against_october, null)) as black_friday_week_high,
    max(if(days_to_christmas between 1 and 7, against_october, null)) as christmas_week_high
from ranked
group by series_group, series, season
