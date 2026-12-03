-- One row per YC batch. YC does not publish start dates, so each season starts on a fixed month: winter in
-- January, spring in April, summer in June and fall in September. Batches dated after today are upcoming: YC lists
-- some of their companies before the batch begins.
with batches as (
    select distinct batch
    from {{ ref('stg_yc_companies') }}
    where batch is not null
),

parsed as (
    select
        batch,
        split(batch, ' ')[offset(0)] as season,
        cast(split(batch, ' ')[offset(1)] as int64) as year
    from batches
)

select
    batch,
    season,
    year,
    case season when 'Winter' then 'W' when 'Spring' then 'X' when 'Summer' then 'S' when 'Fall' then 'F' end
        || substr(cast(year as string), 3) as batch_code,
    date(year, case season when 'Winter' then 1 when 'Spring' then 4 when 'Summer' then 6 when 'Fall' then 9 end, 1) as batch_start,
    year * 10 + case season when 'Winter' then 1 when 'Spring' then 2 when 'Summer' then 3 when 'Fall' then 4 end as batch_order,
    date(year, case season when 'Winter' then 1 when 'Spring' then 4 when 'Summer' then 6 when 'Fall' then 9 end, 1) > current_date() as is_upcoming,
    year >= 2024 as is_four_batches_a_year
from parsed
