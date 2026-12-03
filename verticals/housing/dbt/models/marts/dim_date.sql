-- One row per day from the first sale in the data to the end of this year.
select
    day as date_day,
    date_trunc(day, month) as month_start,
    date_trunc(day, quarter) as quarter_start,
    extract(year from day) as calendar_year,
    extract(quarter from day) as calendar_quarter,
    format_date('%B', day) as month_name,
    -- UK financial year, April to March, labelled like 2025-26
    concat(
        cast(extract(year from date_sub(day, interval 3 month)) as string), '-',
        format('%02d', mod(extract(year from date_sub(day, interval 3 month)) + 1, 100))
    ) as financial_year,
    -- ONS reports affordability on years ending in September
    extract(year from date_add(day, interval 3 month)) as year_ending_september
from unnest(generate_date_array(date '1995-01-01', last_day(current_date(), year))) as day
