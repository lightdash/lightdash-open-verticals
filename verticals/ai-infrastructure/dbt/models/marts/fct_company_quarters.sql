-- Capital spending and revenue for each company and calendar quarter.
--
-- Companies file cash flow figures as year-to-date totals and income figures for the quarter, both repeated in
-- later filings. This model takes the preferred tag and the latest filing for each period, then makes each quarter
-- the year-to-date total less the one three months earlier. A figure filed for three months is used only where no
-- such difference exists (each fiscal year's first quarter), because a few filers have tagged a full year's figure
-- as three months. Fiscal quarters are placed in the calendar quarter holding their midpoint, so Oracle's quarter
-- to the end of August counts as July to September. Where a filer skipped one year-to-date figure (Amazon has no
-- figure to June 2017), the one missing quarter is the next year-to-date total less the quarters around it.
with figures as (
    select * from {{ ref('stg_sec_financials') }}
),

best as (
    select ticker, measure, period_start, period_end, period_days, value_usd
    from figures
    qualify row_number() over (
        partition by ticker, measure, period_start, period_end order by tag_rank, filed desc, accession desc
    ) = 1
),

from_year_to_date as (
    select
        longer.ticker,
        longer.measure,
        date_add(shorter.period_end, interval 1 day) as period_start,
        longer.period_end,
        longer.value_usd - shorter.value_usd as value_usd,
        1 as preference
    from best longer
    inner join best shorter
        on longer.ticker = shorter.ticker
        and longer.measure = shorter.measure
        and longer.period_start = shorter.period_start
        and date_diff(longer.period_end, shorter.period_end, day) between 80 and 100
    where longer.period_days > 100
),

as_filed as (
    select ticker, measure, period_start, period_end, value_usd, 2 as preference
    from best
    where period_days between 80 and 100
),

first_pass as (
    select * from (select * from from_year_to_date union all select * from as_filed)
    qualify row_number() over (partition by ticker, measure, period_end order by preference) = 1
),

-- Each year-to-date total with the quarters already known inside it, and the gaps between them.
known_inside as (
    select
        ytd.ticker,
        ytd.measure,
        ytd.period_start as ytd_start,
        ytd.period_end as ytd_end,
        ytd.value_usd as ytd_value,
        round(ytd.period_days / 91.3) as quarters_expected,
        q.period_start,
        q.period_end,
        q.value_usd,
        lag(q.period_end) over (partition by ytd.ticker, ytd.measure, ytd.period_start, ytd.period_end order by q.period_start)
            as previous_end
    from best ytd
    inner join first_pass q
        on q.ticker = ytd.ticker and q.measure = ytd.measure
        and q.period_start >= ytd.period_start and q.period_end <= ytd.period_end
    where ytd.period_days > 100
),

one_missing as (
    select
        ticker,
        measure,
        any_value(ytd_value) - sum(value_usd) as value_usd,
        date_diff(ytd_end, ytd_start, day) as ytd_days,
        -- the gap is between two known quarters, before the first or after the last
        coalesce(
            max(if(period_start > date_add(previous_end, interval 10 day), date_add(previous_end, interval 1 day), null)),
            if(min(period_start) > date_add(ytd_start, interval 10 day), ytd_start, null),
            if(max(period_end) < date_sub(ytd_end, interval 10 day), date_add(max(period_end), interval 1 day), null)
        ) as period_start,
        coalesce(
            max(if(period_start > date_add(previous_end, interval 10 day), date_sub(period_start, interval 1 day), null)),
            if(min(period_start) > date_add(ytd_start, interval 10 day), date_sub(min(period_start), interval 1 day), null),
            if(max(period_end) < date_sub(ytd_end, interval 10 day), ytd_end, null)
        ) as period_end
    from known_inside
    group by ticker, measure, ytd_start, ytd_end
    having count(*) = any_value(quarters_expected) - 1
),

filled as (
    select ticker, measure, period_start, period_end, value_usd, 3 as preference
    from one_missing
    where date_diff(period_end, period_start, day) between 80 and 100
    -- the shortest year-to-date total, so a trailing twelve months never wins over the fiscal year so far
    qualify row_number() over (partition by ticker, measure, period_end order by ytd_days) = 1
),

quarters as (
    select
        *,
        date_trunc(date_add(period_start, interval div(date_diff(period_end, period_start, day), 2) day), quarter)
            as quarter
    from (select * from first_pass union all select * from filled)
    qualify row_number() over (partition by ticker, measure, period_end order by preference) = 1
),

one_per_quarter as (
    select *
    from quarters
    qualify row_number() over (partition by ticker, measure, quarter order by period_end desc) = 1
),

pivoted as (
    select
        ticker,
        quarter,
        min(period_start) as period_start,
        max(period_end) as period_end,
        sum(if(measure = 'capital_spending', value_usd, null)) as capital_spending_usd,
        sum(if(measure = 'revenue', value_usd, null)) as revenue_usd
    from one_per_quarter
    group by ticker, quarter
),

-- A quarter counts as reported for the cloud companies once the five largest have all filed it.
big_five as (
    select quarter, count(distinct ticker) = 5 as all_big_five_reported
    from pivoted
    where ticker in ('MSFT', 'AMZN', 'GOOGL', 'META', 'ORCL') and capital_spending_usd is not null
    group by quarter
)

select
    concat(pivoted.ticker, '-', cast(pivoted.quarter as string)) as company_quarter_id,
    pivoted.ticker,
    companies.company,
    companies.kind,
    companies.sort_order as company_order,
    pivoted.quarter,
    extract(year from pivoted.quarter) as year,
    format_date('%Y Q%Q', pivoted.quarter) as quarter_label,
    pivoted.quarter = max(pivoted.quarter) over (partition by pivoted.ticker) as is_latest_quarter,
    pivoted.period_start,
    pivoted.period_end,
    pivoted.capital_spending_usd,
    pivoted.revenue_usd,
    coalesce(big_five.all_big_five_reported, false) as all_big_five_reported
from pivoted
inner join {{ ref('companies') }} companies using (ticker)
left join big_five using (quarter)
where pivoted.quarter >= '{{ var("first_month") }}'
