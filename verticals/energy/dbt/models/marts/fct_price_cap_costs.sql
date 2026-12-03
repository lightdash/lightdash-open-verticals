-- What makes up the price cap level, by payment method and cap period. Amounts are pounds a year for a typical customer.
with labelled as (
    select
        *,
        lower(trim(replace(row_label, '*', ''))) as label
    from {{ ref('stg_ofgem_chart_values') }}
    where chart_key in ('price_cap_prepayment', 'price_cap_direct_debit', 'price_cap_standard_credit')
),

dated as (
    select
        *,
        case
            when regexp_contains(label, 'summer|winter') then cast(regexp_extract(label, r'^(\d{4})') as int64)
            when length(regexp_extract(label, r'(\d+)$')) = 2 then 2000 + cast(regexp_extract(label, r'(\d+)$') as int64)
            else cast(regexp_extract(label, r'(\d+)$') as int64)
        end as start_year,
        case
            when regexp_contains(label, 'summer') then 4
            when regexp_contains(label, 'winter') then 10
            when starts_with(label, 'jan') then 1
            when starts_with(label, 'apr') then 4
            when starts_with(label, 'jul') then 7
            when starts_with(label, 'oct') then 10
        end as start_month
    from labelled
)

select
    date(start_year, start_month, 1) as period_start,
    trim(replace(row_label, '*', '')) as cap_period,
    case chart_key
        when 'price_cap_prepayment' then 'Prepayment'
        when 'price_cap_direct_debit' then 'Direct Debit'
        else 'Standard credit'
    end as payment_method,
    case
        when series like '%EBIT%' then 'EBIT'
        when series like '%payment method uplift%' then 'Payment method uplift allowance'
        when lower(series) like 'operating costs and industry charges%' then 'Operating costs and industry charges'
        when series = 'Debt Related Costs' then 'Debt related costs'
        else series
    end as component,
    series = 'Total' as is_total,
    value as amount
from dated
