-- Bank of England rates, UK-wide, one row per month from the first month of any series. Rates
-- are not additive. bank_rate is the last daily Bank Rate published in the month; the three
-- mortgage rates are the Bank's monthly values (stamped at month end) and are empty before
-- January 1995 and in a month the Bank has not yet published. Values are percentages.
with monthly as (
    select
        date_trunc(period_start, month) as period_start,
        series_name,
        value
    from {{ ref('stg_boe_rates') }}
    where value is not null
    qualify row_number() over (partition by date_trunc(period_start, month), series_name order by observation_date desc) = 1
),

months as (
    select period_start
    from unnest(generate_date_array(
        (select min(period_start) from monthly),
        (select max(period_start) from monthly),
        interval 1 month
    )) as period_start
)

select
    months.period_start,
    'month' as period_type,
    format_date('%Y-%m', months.period_start) as period_label,
    max(if(monthly.series_name = 'bank_rate', monthly.value, null)) as bank_rate,
    max(if(monthly.series_name = 'fixed_2yr_75ltv', monthly.value, null)) as fixed_2yr_75ltv,
    max(if(monthly.series_name = 'fixed_5yr_75ltv', monthly.value, null)) as fixed_5yr_75ltv,
    max(if(monthly.series_name = 'revert_to_rate', monthly.value, null)) as revert_to_rate
from months
left join monthly using (period_start)
group by 1
