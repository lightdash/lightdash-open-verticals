-- One row per country (or Ember region) and month: electricity generated and used, the mix in terawatt hours and the
-- CO2 it released, from Ember's monthly electricity data. Shares and CO2 per kWh are metrics in the semantic layer,
-- worked out from the sums so they stay right for any group of months or countries.
with pivoted as (
    select
        country_code,
        month_start,
        sum(if(source = 'Total generation', generation_twh, null)) as generation_twh,
        sum(if(source = 'Total generation', emissions_mtco2e, null)) as emissions_mtco2e,
        sum(if(source = 'Demand', generation_twh, null)) as demand_twh,
        sum(if(source = 'Net imports', generation_twh, null)) as net_imports_twh,
        sum(if(source = 'Fossil', generation_twh, null)) as fossil_twh,
        sum(if(source = 'Clean', generation_twh, null)) as clean_twh,
        sum(if(source = 'Renewables', generation_twh, null)) as renewables_twh,
        sum(if(source = 'Wind and solar', generation_twh, null)) as wind_and_solar_twh,
        sum(if(source = 'Wind', generation_twh, null)) as wind_twh,
        sum(if(source = 'Solar', generation_twh, null)) as solar_twh,
        sum(if(source = 'Coal', generation_twh, null)) as coal_twh,
        sum(if(source = 'Gas', generation_twh, null)) as gas_twh,
        sum(if(source = 'Nuclear', generation_twh, null)) as nuclear_twh,
        sum(if(source = 'Hydro', generation_twh, null)) as hydro_twh
    from {{ ref('stg_ember_generation_monthly') }}
    group by 1, 2
),

window_end as (
    select max(month_start) as month_start
    from {{ ref('stg_ember_generation_monthly') }}
    where country_code = 'GBR' and source = 'Total generation'
)

select
    pivoted.*,
    extract(year from pivoted.month_start) as year,
    pivoted.month_start between date_sub(window_end.month_start, interval 11 month) and window_end.month_start as is_in_latest_12_months,
    pivoted.month_start = window_end.month_start as is_latest_month
from pivoted
cross join window_end
where pivoted.generation_twh is not null
