-- One row per footfall series and week since July 2024: shop visits by region and by kind of place, from BT Active
-- Intelligence via ONS, as an index where 100 is the 2023 weekly average. Weeks run Monday to Sunday.
with footfall as (
    select
        if(series_group = 'region', 'Region', 'Kind of place') as series_group,
        case series
            when 'District or Local Centre' then 'Local centres'
            when 'Town and City Centres' then 'Town and city centres'
            when 'Retail Parks' then 'Retail parks'
            else series
        end as series,
        week_ending,
        value,
        {{ christmas_season('week_ending') }} as season
    from {{ ref('stg_footfall_values') }}
),

october as (
    select series, season, avg(value) as october_average
    from footfall
    where extract(month from week_ending) = 10
    group by 1, 2
),

weeks as (
    select
        f.*,
        {{ black_friday('f.season') }} as black_friday,
        lag(value) over (partition by series order by week_ending) as week_before,
        lag(week_ending) over (partition by series order by week_ending) as week_before_ending,
        avg(value) over (partition by series order by week_ending rows between 2 preceding and 2 following) as neighbours_average,
        count(*) over (partition by series order by week_ending rows between 2 preceding and 2 following) as neighbours
    from footfall f
)

select
    w.series_group,
    w.series,
    case
        when w.series = 'UK total' then 0
        when w.series in ('England', 'Scotland', 'Wales', 'Northern Ireland') then 1
        when w.series_group = 'Region' then 2
        else 3
    end as series_order,
    w.week_ending,
    date_sub(w.week_ending, interval 6 day) as week_starting,
    w.season,
    cast(w.season as string) as season_label,
    case
        when w.week_ending = date_add(w.black_friday, interval 2 day) then 'Black Friday week'
        when w.week_ending between date(w.season, 12, 18) and date(w.season, 12, 24) then 'Last full week before Christmas'
        when w.week_ending between date(w.season, 12, 25) and date(w.season + 1, 1, 7) then 'Christmas and New Year'
        else 'Another week'
    end as christmas_week,
    w.week_ending between date(w.season, 12, 16) and date(w.season + 1, 1, 9) as is_near_christmas,
    if(w.series_group = 'Region' and w.series not in ('UK total', 'England'), w.series, null) as weather_region,
    w.week_ending <= (select max(spend_date) from {{ ref('stg_revolut_spending_values') }}) as is_covered_by_card_spending,
    w.week_ending > date_sub((select max(week_ending) from footfall), interval 13 week) as is_latest_13_weeks,
    w.value as index_value,
    if(date_diff(w.week_ending, w.week_before_ending, day) = 7, safe_divide(w.value, w.week_before), null) as against_week_before,
    safe_divide(w.value, l.value) as against_last_year,
    safe_divide(w.value, o.october_average) as against_october,
    if(w.neighbours = 5, safe_divide(w.value, w.neighbours_average), null) as against_neighbouring_weeks
from weeks w
left join footfall l on l.series = w.series and l.week_ending = date_sub(w.week_ending, interval 364 day)
left join october o on o.series = w.series and o.season = w.season
