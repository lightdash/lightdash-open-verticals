-- Rates are not additive. Each monthly value is the staged monthly value, and bank_rate is the
-- last daily Bank Rate published in the month. The daily fact holds every staged Bank Rate.
{%- set monthly_fact -%}
select fact.period_start, cell.series_name, cell.value
from {{ ref('fct_interest_rates') }} fact
cross join unnest([
    struct('bank_rate' as series_name, fact.bank_rate as value),
    struct('fixed_2yr_75ltv', fact.fixed_2yr_75ltv),
    struct('fixed_5yr_75ltv', fact.fixed_5yr_75ltv),
    struct('revert_to_rate', fact.revert_to_rate)
]) cell
where cell.value is not null
{%- endset -%}
{%- set monthly_staged -%}
select date_trunc(period_start, month) as period_start, series_name, value
from {{ ref('stg_boe_rates') }}
where value is not null
qualify row_number() over (partition by date_trunc(period_start, month), series_name order by observation_date desc) = 1
{%- endset -%}
{%- set daily_fact -%}
select date, bank_rate from {{ ref('fct_bank_rate_daily') }}
{%- endset -%}
{%- set daily_staged -%}
select observation_date as date, value as bank_rate from {{ ref('stg_boe_rates') }} where series_name = 'bank_rate'
{%- endset %}
select * from (
{{ rows_that_differ(monthly_fact, monthly_staged, ['period_start', 'series_name'], ['value']) }}
)
union all
select * from (
{{ rows_that_differ(daily_fact, daily_staged, ['date'], ['bank_rate']) }}
)
