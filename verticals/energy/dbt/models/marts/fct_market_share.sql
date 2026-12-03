-- Domestic market share by supplier, fuel and quarter (Great Britain).
with shares as (
    select
        {{ quarter_start('row_label') }} as quarter_start,
        row_label as quarter,
        case chart_key when 'electricity_market_share' then 'Electricity' else 'Gas' end as fuel,
        {{ supplier_name('series') }} as supplier,
        value as market_share
    from {{ ref('stg_ofgem_chart_values') }}
    where chart_key in ('electricity_market_share', 'gas_market_share')
)

select
    shares.quarter_start,
    shares.quarter,
    shares.fuel,
    shares.supplier,
    case
        when shares.supplier in ('British Gas', 'EDF', 'E.ON', 'npower', 'Scottish Power', 'SSE') then 'Big six brands'
        when shares.supplier = 'Small suppliers' then 'Small suppliers'
        else 'Newer suppliers'
    end as supplier_group,
    shares.market_share,
    shares.market_share > 0 as has_customers,
    shares.quarter_start = max(shares.quarter_start) over () as is_latest_quarter,
    shares.market_share - coalesce(one_year.market_share, 0) as share_change_1y,
    shares.market_share - coalesce(five_years.market_share, 0) as share_change_5y,
    shares.market_share != coalesce(five_years.market_share, 0) as has_share_change_5y
from shares
left join shares one_year
    on one_year.fuel = shares.fuel and one_year.supplier = shares.supplier
    and one_year.quarter_start = date_sub(shares.quarter_start, interval 1 year)
left join shares five_years
    on five_years.fuel = shares.fuel and five_years.supplier = shares.supplier
    and five_years.quarter_start = date_sub(shares.quarter_start, interval 5 year)
