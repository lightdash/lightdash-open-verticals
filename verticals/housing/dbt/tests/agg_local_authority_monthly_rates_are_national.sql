-- Bank Rate and the mortgage rates are national attributes of the month: every authority row
-- for a month carries the same value, and that value is the month's value in
-- fct_interest_rates (empty only where the Bank published none for that month).
with by_month as (
    select
        month,
        count(distinct bank_rate) as bank_rate_values,
        count(distinct fixed_2yr_75ltv) as fixed_2yr_values,
        count(distinct fixed_5yr_75ltv) as fixed_5yr_values,
        count(distinct revert_to_rate) as revert_to_rate_values,
        countif(bank_rate is null) as bank_rate_empty,
        countif(fixed_2yr_75ltv is null) as fixed_2yr_empty,
        countif(fixed_5yr_75ltv is null) as fixed_5yr_empty,
        countif(revert_to_rate is null) as revert_to_rate_empty,
        any_value(bank_rate) as bank_rate,
        any_value(fixed_2yr_75ltv) as fixed_2yr_75ltv,
        any_value(fixed_5yr_75ltv) as fixed_5yr_75ltv,
        any_value(revert_to_rate) as revert_to_rate,
        count(*) as row_count
    from {{ ref('agg_local_authority_monthly') }}
    group by 1
)

select by_month.*
from by_month
left join {{ ref('fct_interest_rates') }} rates on rates.period_start = by_month.month
where by_month.bank_rate_values != if(rates.bank_rate is null, 0, 1)
   or by_month.fixed_2yr_values != if(rates.fixed_2yr_75ltv is null, 0, 1)
   or by_month.fixed_5yr_values != if(rates.fixed_5yr_75ltv is null, 0, 1)
   or by_month.revert_to_rate_values != if(rates.revert_to_rate is null, 0, 1)
   or by_month.bank_rate_empty not in (0, by_month.row_count)
   or by_month.fixed_2yr_empty not in (0, by_month.row_count)
   or by_month.fixed_5yr_empty not in (0, by_month.row_count)
   or by_month.revert_to_rate_empty not in (0, by_month.row_count)
   or by_month.bank_rate is distinct from rates.bank_rate
   or by_month.fixed_2yr_75ltv is distinct from rates.fixed_2yr_75ltv
   or by_month.fixed_5yr_75ltv is distinct from rates.fixed_5yr_75ltv
   or by_month.revert_to_rate is distinct from rates.revert_to_rate
