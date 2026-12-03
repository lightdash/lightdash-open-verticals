-- One row per 2021 neighbourhood with the newest figures from the facts, each over its own period:
--   sales: standard sales (category A) in the 36 complete months before the two provisional ones, and their exact
--     median price, given only where there are 10 or more;
--   population: the newest ONS mid-year estimate for the neighbourhood;
--   crime: the newest 12 months of data.police.uk, given only where the police force of the neighbourhood's area
--     published all 12 (not published is never zero). British Transport Police merged into the neighbourhood
--     rows in fct_crime but has published nothing since February 2025, so the window, wholly after that, has no
--     railway crimes in any neighbourhood: consistent, but not the whole picture;
--   energy: the newest year's published median domestic electricity and gas use per meter.
with sales_window as (
    select max(sale_month) as last_month, date_sub(max(sale_month), interval 35 month) as first_month
    from {{ ref('fct_sales') }}
    where not is_provisional
),

window_sales as (
    select sales.lsoa_code, sales.price_gbp
    from {{ ref('fct_sales') }} sales
    cross join sales_window
    where sales.sale_category = 'Standard'
      and sales.lsoa_code is not null
      and sales.sale_month between sales_window.first_month and sales_window.last_month
),

sales as (
    select distinct
        lsoa_code,
        count(*) over (partition by lsoa_code) as standard_sales,
        percentile_cont(price_gbp, 0.5) over (partition by lsoa_code) as median_price_gbp
    from window_sales
),

population as (
    select lsoa_code, population, period_label as population_label
    from {{ ref('fct_population') }}
    where area_level = 'neighbourhood'
    qualify rank() over (order by period_start desc) = 1
),

crime_months as (
    select distinct month
    from {{ ref('int_police_force_coverage') }}
    qualify dense_rank() over (order by month desc) <= 12
),

crime_coverage as (
    select coverage.police_force_area_code, countif(coverage.is_published) as months_published
    from {{ ref('int_police_force_coverage') }} coverage
    join crime_months using (month)
    group by 1
),

crimes as (
    select crime.lsoa_code, sum(crime.crimes) as crimes
    from {{ ref('fct_crime') }} crime
    join crime_months using (month)
    where crime.lsoa_code is not null
      and crime.is_force_published
    group by 1
),

labels as (
    select
        concat(format_date('%B %Y', sales_window.first_month), ' to ', format_date('%B %Y', sales_window.last_month))
            as sales_period_label,
        concat(format_date('%B %Y', min(crime_months.month)), ' to ', format_date('%B %Y', max(crime_months.month)))
            as crime_period_label
    from sales_window
    cross join crime_months
    group by sales_window.first_month, sales_window.last_month
),

energy as (
    select lsoa_code, electricity_median_kwh_per_meter, gas_median_kwh_per_meter, period_label as energy_year_label
    from {{ ref('fct_energy_consumption') }}
    qualify rank() over (order by year desc) = 1
)

select
    neighbourhoods.lsoa_code,
    coalesce(sales.standard_sales, 0) as standard_sales_last_36_months,
    if(sales.standard_sales >= 10, sales.median_price_gbp, null) as median_price_last_36_months_gbp,
    labels.sales_period_label,
    population.population,
    population.population_label,
    if(crime_coverage.months_published = 12, coalesce(crimes.crimes, 0), null) as crimes_last_12_months,
    coalesce(crime_coverage.months_published, 0) as crime_months_published_last_12,
    if(crime_coverage.months_published = 12, population.population, null) as population_where_crime_published,
    labels.crime_period_label,
    energy.electricity_median_kwh_per_meter,
    energy.gas_median_kwh_per_meter,
    energy.energy_year_label
from {{ ref('dim_neighbourhood') }} neighbourhoods
cross join labels
left join sales using (lsoa_code)
left join population using (lsoa_code)
left join crime_coverage using (police_force_area_code)
left join crimes using (lsoa_code)
left join energy using (lsoa_code)
