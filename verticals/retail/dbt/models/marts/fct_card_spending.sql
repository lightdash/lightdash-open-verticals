-- One row per Revolut spending series and day since January 2020, every day of the year: the spending index by
-- category and by age, and the share of transactions made online. Each figure is ONS's 7-day rolling average for
-- the week ending that day, so a Sunday's figure covers the same Monday to Sunday as an ONS footfall week.
with spending as (
    select
        series_group,
        series,
        spend_date,
        value
    from {{ ref('stg_revolut_spending_values') }}
    where not (series_group = 'age' and series = 'Total')
),

newest as (
    select max(spend_date) as newest_day from spending
)

select
    s.series_group,
    case s.series_group
        when 'category' then if(s.series = 'Total', 'All spending', s.series)
        when 'age' then concat('Aged ', replace(s.series, '+', ' and over'))
        else 'Online share'
    end as series,
    case s.series_group when 'category' then if(s.series = 'Total', 0, 1) when 'age' then 2 else 3 end as series_order,
    s.spend_date,
    {{ christmas_season('s.spend_date') }} as season,
    if(s.series_group = 'online', null, s.value) as index_value,
    if(s.series_group = 'online', null, s.value * m.to_latest_prices) as index_in_latest_prices,
    if(s.series_group = 'online', s.value / 100, null) as online_share,
    safe_divide(s.value, lag(s.value, 7) over (partition by s.series_group, s.series order by s.spend_date)) as against_seven_days_before,
    extract(month from s.spend_date) = extract(month from n.newest_day)
        and extract(day from s.spend_date) <= extract(day from n.newest_day) as is_same_days_as_newest_month,
    s.spend_date = n.newest_day as is_newest_day,
    m.is_cpi_published
from spending s
cross join newest n
left join {{ ref('dim_months') }} m on m.month_start = date_trunc(s.spend_date, month)
