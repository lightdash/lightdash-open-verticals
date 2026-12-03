-- Domestic customers switching supplier, by fuel and month. "Other suppliers" are those outside the large legacy group.
select
    parse_date('%m/%d/%Y', row_label) as month_start,
    if(regexp_contains(series, 'electricity'), 'Electricity', 'Gas') as fuel,
    cast(max(if(starts_with(series, 'Total'), value, null)) as int64) as switches,
    cast(max(if(starts_with(series, 'Switches to'), value, null)) as int64) as switches_to_other_suppliers,
    cast(max(if(starts_with(series, 'Net gains'), value, null)) as int64) as net_gains_for_other_suppliers
from {{ ref('stg_ofgem_chart_values') }}
where chart_key = 'switching'
group by 1, 2
