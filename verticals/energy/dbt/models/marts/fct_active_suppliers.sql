-- Number of active domestic suppliers by the fuels they supply.
select
    {{ month_start_from_mon_yy('row_label') }} as month_start,
    series as supplies,
    cast(value as int64) as suppliers
from {{ ref('stg_ofgem_chart_values') }}
where chart_key = 'active_suppliers'
