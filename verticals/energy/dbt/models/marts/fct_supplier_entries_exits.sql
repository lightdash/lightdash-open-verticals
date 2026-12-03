-- Suppliers entering and leaving the domestic market each quarter. Exits are published as negative numbers; here they are positive.
select
    {{ quarter_start('row_label') }} as quarter_start,
    row_label as quarter,
    cast(max(if(series = 'Supplier entries', value, null)) as int64) as entries,
    cast(abs(max(if(series = 'Supplier exits', value, null))) as int64) as exits,
    cast(max(if(series = 'Continuing active suppliers', value, null)) as int64) as continuing_suppliers
from {{ ref('stg_ofgem_chart_values') }}
where chart_key = 'entries_and_exits'
group by 1, 2
