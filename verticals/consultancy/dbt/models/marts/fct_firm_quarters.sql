-- Revenue and operating income for each listed consultancy and calendar quarter.
--
-- Companies file income figures for each quarter in 10-Qs but only the full year in 10-Ks, and repeat figures in
-- later filings. Where a 10-K tags all four quarters of a
-- year and they add up to that 10-K's full year, those four are used as a matched set (the latest such 10-K), so a
-- firm that restates (as Huron did after selling its legal business in 2015) never mixes old and new figures in one
-- year. Otherwise this model takes the preferred tag and the first filing for each period
-- (figures as originally reported, consistent with the 10-Qs of the same year), then makes each quarter
-- the year-to-date total less the one three months earlier. A figure filed for three months is used only where no
-- such difference exists (each fiscal year's first quarter), because a few filers have tagged a full year's figure
-- as three months. Fiscal quarters are placed in the calendar quarter holding their midpoint, so Accenture's quarter
-- to the end of August counts as July to September. Where a filer skipped one year-to-date figure (Amazon has no
-- figure to June 2017), the one missing quarter is the next year-to-date total less the quarters around it.
with figures as (
    select * from {{ ref('stg_sec_consultancies') }}
),

best as (
    select ticker, measure, period_start, period_end, period_days, value_usd
    from figures
    qualify row_number() over (
        partition by ticker, measure, period_start, period_end order by tag_rank, filed, accession
    ) = 1
),

-- Quarters a 10-K tags itself, kept only where its four quarters add up to the same 10-K's full year.
annual_report_quarters as (
    select q.ticker, q.measure, q.period_start, q.period_end, q.value_usd, q.filed, q.accession,
        y.period_start as year_start, y.value_usd as year_value
    from figures q
    inner join figures y
        on y.accession = q.accession and y.ticker = q.ticker and y.measure = q.measure and y.tag = q.tag
        and y.period_days > 350 and y.period_days < 380
        and q.period_start >= y.period_start and q.period_end <= y.period_end
    where q.form like '10-K%' and q.period_days between 80 and 100
    qualify row_number() over (partition by q.accession, q.measure, q.period_start, q.period_end order by q.tag_rank) = 1
),

matched_sets as (
    select ticker, measure, accession, year_start
    from annual_report_quarters
    group by ticker, measure, accession, year_start
    having count(*) = 4 and abs(sum(value_usd) - any_value(year_value)) <= 0.005 * abs(any_value(year_value))
),

from_annual_report as (
    select q.ticker, q.measure, q.period_start, q.period_end, q.value_usd, 0 as preference
    from annual_report_quarters q
    inner join matched_sets using (ticker, measure, accession, year_start)
    qualify row_number() over (partition by q.ticker, q.measure, q.period_end order by q.filed desc, q.accession desc) = 1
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
    select * from (select * from from_annual_report union all select * from from_year_to_date union all select * from as_filed)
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
        sum(if(measure = 'revenue', value_usd, null)) as revenue_usd,
        sum(if(measure = 'operating_income', value_usd, null)) as operating_income_usd
    from one_per_quarter
    group by ticker, quarter
)

select
    concat(pivoted.ticker, '-', cast(pivoted.quarter as string)) as firm_quarter_key,
    firms.firm_key,
    pivoted.ticker,
    pivoted.quarter,
    pivoted.period_start,
    pivoted.period_end,
    pivoted.revenue_usd,
    pivoted.operating_income_usd,
    prior.revenue_usd as revenue_year_before_usd,
    -- the federal fiscal year (October to September) the quarter falls in
    extract(year from date_add(pivoted.quarter, interval 3 month)) as federal_fiscal_year,
    row_number() over (partition by pivoted.ticker order by pivoted.quarter desc) as quarters_back
from pivoted
inner join {{ ref('firms') }} firms using (ticker)
left join pivoted prior
    on prior.ticker = pivoted.ticker and prior.quarter = date_sub(pivoted.quarter, interval 1 year)
-- Leidos (then SAIC) changed its fiscal year in 2012; its transition filings difference into two negative quarters, dropped here.
where pivoted.quarter >= '2008-01-01' and pivoted.revenue_usd > 0
