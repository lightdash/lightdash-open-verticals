-- Each large supplier's average standard variable tariff and cheapest tariff, against the market's cheapest and the cap. A snapshot.
select
    {{ supplier_name('row_label') }} as supplier,
    max(if(series like '%standard variable tariff', value, null)) as standard_variable_tariff,
    max(if(series like 'Supplier%cheapest%', value, null)) as cheapest_tariff,
    max(if(series like 'Market cheapest%', value, null)) as market_cheapest_tariff,
    max(if(series = 'Default tariff cap', value, null)) as default_tariff_cap
from {{ ref('stg_ofgem_chart_values') }}
where chart_key = 'supplier_tariff_prices'
group by 1
