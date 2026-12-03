-- One row per month with no gap from the first month of any series to the last, and each series
-- has a value in every month from its own first month to its own last month.
with months as (
    select
        count(*) as row_count,
        date_diff(max(period_start), min(period_start), month) + 1 as months_spanned
    from {{ ref('fct_interest_rates') }}
),

series as (
    select cell.series_name, fact.period_start, cell.value
    from {{ ref('fct_interest_rates') }} fact
    cross join unnest([
        struct('bank_rate' as series_name, fact.bank_rate as value),
        struct('fixed_2yr_75ltv', fact.fixed_2yr_75ltv),
        struct('fixed_5yr_75ltv', fact.fixed_5yr_75ltv),
        struct('revert_to_rate', fact.revert_to_rate)
    ]) cell
),

spans as (
    select series_name, min(period_start) as first_month, max(period_start) as last_month
    from series
    where value is not null
    group by 1
)

select 'months missing' as problem, cast(null as string) as series_name, cast(null as date) as period_start
from months
where row_count != months_spanned or row_count = 0

union all

select 'series has a gap', series.series_name, series.period_start
from series
join spans using (series_name)
where series.period_start between spans.first_month and spans.last_month
  and series.value is null

union all

select 'series has no values', expected_name, cast(null as date)
from unnest(['bank_rate', 'fixed_2yr_75ltv', 'fixed_5yr_75ltv', 'revert_to_rate']) as expected_name
where expected_name not in (select series_name from spans)
