-- Domestic customer accounts by supplier, fuel and tariff type, excluding prepayment. A snapshot of the latest published quarter.
select
    case chart_key when 'electricity_accounts' then 'Electricity' else 'Gas' end as fuel,
    {{ supplier_name('row_label') }} as supplier,
    series as tariff_type,
    series like 'Default%' as is_default_tariff,
    cast(value as int64) as accounts
from {{ ref('stg_ofgem_chart_values') }}
where chart_key in ('electricity_accounts', 'gas_accounts')
