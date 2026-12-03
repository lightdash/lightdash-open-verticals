-- One row per current local authority and calendar year from 1995: the hub that lines up the
-- sources that count years differently, so they can be compared side by side in the explorer
-- with no pre-joined table. Each fact joins it on its authority and the calendar year its
-- period starts in, and keeps its own measures:
-- * sales, rents and earnings: the calendar year itself;
-- * possessions and planning: the four calendar quarters of the year (each fact's
--   quarters_published_in_year shows a part-year);
-- * housing supply, house building and council tax: the financial year starting in April of
--   the year (financial_year gives its label);
-- * affordability: the ONS year ending September of the year (affordability_period_label).
-- The hub itself holds only those alignment labels and the figures that combine two sources or
-- need the year-ending-September alignment, all from placed rows under today's authorities:
-- * standard_sales_median_price_year_ending_september_gbp, our exact median of standard sales
--   for the ONS affordability year, which matches the ONS median price on fct_affordability;
-- * rental_yield, twelve months' average rent over the calendar year's standard-sales median
--   (only where 10 or more standard sales), using rents published under the authority's own
--   current code;
-- * rates per 1,000 dwellings, using the 2026 Valuation Office stock, so they are given only
--   for the two most recent complete calendar years (all 12 months of sales, all four quarters
--   of possessions), with the counts and dwellings behind each rate so they can be added over
--   authorities. A possession rate needs the authority to have placed possession rows that year
--   (has_possession_figures): Barnsley's history before 2025 is unplaced, so it has none.
-- * for all four nations (the hub holds Scotland's and Northern Ireland's councils too, which
--   have no figures from the England and Wales sources):
--   - new_homes_completed_per_1000_people, the calendar year's completions (fct_new_homes, only
--     years with all four quarters) over the ONS mid-year population (fct_population): England,
--     Scotland and Northern Ireland, not Wales;
--   - price_to_pay_ratio, the year's median sale price (fct_council_house_prices, complete
--     years) over the median gross annual pay of residents (fct_earnings, ONS ASHE table 8):
--     England, Wales and Scotland, as the earnings file has no Northern Irish councils. It is
--     not the ONS affordability ratio, which uses workplace pay and the year ending September.
--   Each comes with the counts behind it, so a rate over several councils is their sum over sum.
-- * short lets, on the row for the year of Inside Airbnb's newest scrape and only for the councils
--   the scrape covers (London's boroughs, Bristol, Greater Manchester's ten and Edinburgh): active
--   whole-home Airbnb listings (reviewed in the last 12 months, fct_short_lets) per 1,000 dwellings
--   (the 2026 Valuation Office stock, England and Wales), per 1,000 people (the newest ONS
--   mid-year population, all four nations), per home sold (sales in the newest complete calendar
--   year, England and Wales) and per long-term empty home (the newest October count, England).
with spine as (
    select la.local_authority_code, year
    from {{ ref('dim_local_authority') }} la
    cross join unnest(generate_array(1995, extract(year from current_date()))) as year
),

sales as (
    select
        local_authority_code,
        extract(year from sale_date) as year,
        count(*) as sales_count,
        countif(sale_category = 'Standard') as standard_sales_count
    from {{ ref('fct_sales') }}
    where has_geography
    group by 1, 2
),

standard_medians as (
    select distinct
        local_authority_code,
        extract(year from sale_date) as year,
        percentile_cont(price_gbp, 0.5) over (
            partition by local_authority_code, extract(year from sale_date)
        ) as standard_sales_median_price_gbp
    from {{ ref('fct_sales') }}
    where has_geography and sale_category = 'Standard'
),

standard_medians_september as (
    -- the year ending September, which is the ONS affordability year
    select distinct
        local_authority_code,
        extract(year from date_add(sale_date, interval 3 month)) as year,
        percentile_cont(price_gbp, 0.5) over (
            partition by local_authority_code, extract(year from date_add(sale_date, interval 3 month))
        ) as standard_sales_median_price_year_ending_september_gbp
    from {{ ref('fct_sales') }}
    where has_geography and sale_category = 'Standard'
),

rents as (
    select
        local_authority_code,
        extract(year from period_start) as year,
        avg(average_rent_gbp) as average_rent_gbp
    from {{ ref('fct_rents') }}
    where area_code_published = local_authority_code
    group by 1, 2
),

possessions as (
    -- an authority with any placed row in the year was covered by the publisher, which shows a
    -- zero as an absent row
    select
        local_authority_code,
        extract(year from period_start) as year,
        coalesce(sum(if(possession_type != 'Other' and possession_action = 'Claims', value, null)), 0) as claims,
        coalesce(sum(if(possession_type != 'Other' and possession_action = 'Repossessions', value, null)), 0) as repossessions
    from {{ ref('fct_possessions') }}
    where local_authority_code is not null
    group by 1, 2
),

stock as (
    select local_authority_code, dwellings
    from {{ ref('fct_council_tax_stock') }}
    where local_authority_code is not null and band = 'All'
),

new_homes as (
    select local_authority_code, year, sum(dwellings) as completions
    from {{ ref('fct_new_homes') }}
    where stage = 'completions' and is_complete_year
    group by 1, 2
),

population as (
    select local_authority_code, extract(year from period_start) as year, population
    from {{ ref('fct_population') }}
    where area_level = 'local_authority' and area_code_published = local_authority_code
),

council_prices as (
    select local_authority_code, year, median_price_gbp
    from {{ ref('fct_council_house_prices') }}
    where is_complete_year
),

pay as (
    -- under the council's own current code, or one of Scotland's four replaced codes (the same
    -- council after a small boundary change); never an abolished English or Welsh authority's
    select local_authority_code, extract(year from period_start) as year, median_annual_pay_gbp
    from {{ ref('fct_earnings') }}
    where local_authority_code is not null
      and median_annual_pay_gbp is not null
      and (
          area_code_published = local_authority_code
          or area_code_published in (select old_code from {{ ref('scottish_council_code_changes') }})
      )
    qualify row_number() over (
        partition by local_authority_code, extract(year from period_start)
        order by area_code_published = local_authority_code desc
    ) = 1
),

short_lets as (
    select
        local_authority_code,
        snapshot_year as year,
        min(snapshot_date) as short_let_snapshot_date,
        countif(is_active) as active_short_lets,
        countif(is_active and is_whole_home) as active_whole_home_short_lets
    from {{ ref('fct_short_lets') }}
    where is_in_city_area
    group by 1, 2
),

latest_population as (
    select local_authority_code, population
    from {{ ref('fct_population') }}
    where area_level = 'local_authority' and area_code_published = local_authority_code
    qualify row_number() over (partition by local_authority_code order by period_start desc) = 1
),

latest_empty_homes as (
    select local_authority_code, long_term_empty_homes
    from {{ ref('fct_empty_homes') }}
    where is_latest_count and local_authority_code is not null
),

complete_sales_years as (
    -- the two newest calendar years with all twelve months of sales
    select extract(year from sale_month) as year
    from {{ ref('fct_sales') }}
    group by 1
    having count(distinct sale_month) = 12
    qualify dense_rank() over (order by year desc) <= 2
),

complete_possession_years as (
    -- the two newest calendar years with all four quarters of possessions
    select extract(year from period_start) as year
    from {{ ref('fct_possessions') }}
    group by 1
    having count(distinct period_start) = 4
    qualify dense_rank() over (order by year desc) <= 2
),

latest_complete_sales as (
    select sales.local_authority_code, sales.sales_count
    from sales
    where sales.year = (select max(year) from complete_sales_years)
),

rated as (
    select
        spine.local_authority_code,
        spine.year,
        standard_medians_september.standard_sales_median_price_year_ending_september_gbp,
        if(
            sales.standard_sales_count >= 10,
            safe_divide(12 * rents.average_rent_gbp, standard_medians.standard_sales_median_price_gbp),
            null
        ) as rental_yield,
        possessions.local_authority_code is not null as has_possession_figures,
        if(complete_sales_years.year is not null and stock.dwellings is not null, sales.sales_count, null) as sales_in_rate_year,
        if(complete_sales_years.year is not null and sales.sales_count is not null, stock.dwellings, null) as dwellings_in_sales_rate_year,
        if(complete_possession_years.year is not null and stock.dwellings is not null, possessions.claims, null) as possession_claims_in_rate_year,
        if(complete_possession_years.year is not null and stock.dwellings is not null, possessions.repossessions, null) as repossessions_in_rate_year,
        if(complete_possession_years.year is not null and possessions.local_authority_code is not null, stock.dwellings, null) as dwellings_in_possession_rate_year,
        complete_possession_years.year is not null
            and spine.year = (select max(year) from complete_possession_years) as is_latest_possession_rate_year,
        if(population.population is not null, new_homes.completions, null) as new_homes_completed_in_rate_year,
        if(new_homes.completions is not null, population.population, null) as population_in_rate_year,
        if(pay.median_annual_pay_gbp is not null, council_prices.median_price_gbp, null) as median_price_for_ratio_gbp,
        if(council_prices.median_price_gbp is not null, pay.median_annual_pay_gbp, null) as median_annual_pay_for_ratio_gbp,
        short_lets.short_let_snapshot_date,
        short_lets.active_short_lets,
        short_lets.active_whole_home_short_lets,
        if(short_lets.year is not null, stock.dwellings, null) as dwellings_for_short_let_rate,
        if(short_lets.year is not null, latest_population.population, null) as population_for_short_let_rate,
        if(short_lets.year is not null, latest_complete_sales.sales_count, null) as homes_sold_for_short_let_rate,
        if(short_lets.year is not null, latest_empty_homes.long_term_empty_homes, null) as long_term_empty_homes_for_short_let_rate
    from spine
    left join sales using (local_authority_code, year)
    left join standard_medians using (local_authority_code, year)
    left join standard_medians_september using (local_authority_code, year)
    left join rents using (local_authority_code, year)
    left join possessions using (local_authority_code, year)
    left join stock using (local_authority_code)
    left join complete_sales_years on complete_sales_years.year = spine.year
    left join complete_possession_years on complete_possession_years.year = spine.year
    left join new_homes on new_homes.local_authority_code = spine.local_authority_code and new_homes.year = spine.year
    left join population on population.local_authority_code = spine.local_authority_code and population.year = spine.year
    left join council_prices on council_prices.local_authority_code = spine.local_authority_code and council_prices.year = spine.year
    left join pay on pay.local_authority_code = spine.local_authority_code and pay.year = spine.year
    left join short_lets on short_lets.local_authority_code = spine.local_authority_code and short_lets.year = spine.year
    left join latest_population on latest_population.local_authority_code = spine.local_authority_code
    left join latest_complete_sales on latest_complete_sales.local_authority_code = spine.local_authority_code
    left join latest_empty_homes on latest_empty_homes.local_authority_code = spine.local_authority_code
)

select
    local_authority_code,
    year,
    concat(cast(year as string), '-', format('%02d', mod(year + 1, 100))) as financial_year,
    concat('Year ending September ', cast(year as string)) as affordability_period_label,
    standard_sales_median_price_year_ending_september_gbp,
    rental_yield,
    has_possession_figures,
    sales_in_rate_year,
    dwellings_in_sales_rate_year,
    1000 * safe_divide(sales_in_rate_year, dwellings_in_sales_rate_year) as sales_per_1000_dwellings,
    possession_claims_in_rate_year,
    repossessions_in_rate_year,
    dwellings_in_possession_rate_year,
    1000 * safe_divide(possession_claims_in_rate_year, dwellings_in_possession_rate_year) as possession_claims_per_1000_dwellings,
    1000 * safe_divide(repossessions_in_rate_year, dwellings_in_possession_rate_year) as repossessions_per_1000_dwellings,
    is_latest_possession_rate_year,
    new_homes_completed_in_rate_year,
    population_in_rate_year,
    1000 * safe_divide(new_homes_completed_in_rate_year, population_in_rate_year) as new_homes_completed_per_1000_people,
    median_price_for_ratio_gbp,
    median_annual_pay_for_ratio_gbp,
    safe_divide(median_price_for_ratio_gbp, median_annual_pay_for_ratio_gbp) as price_to_pay_ratio,
    short_let_snapshot_date,
    active_short_lets,
    active_whole_home_short_lets,
    dwellings_for_short_let_rate,
    1000 * safe_divide(active_whole_home_short_lets, dwellings_for_short_let_rate) as whole_home_short_lets_per_1000_dwellings,
    population_for_short_let_rate,
    1000 * safe_divide(active_whole_home_short_lets, population_for_short_let_rate) as whole_home_short_lets_per_1000_people,
    homes_sold_for_short_let_rate,
    safe_divide(active_whole_home_short_lets, homes_sold_for_short_let_rate) as whole_home_short_lets_per_home_sold,
    long_term_empty_homes_for_short_let_rate,
    safe_divide(active_whole_home_short_lets, long_term_empty_homes_for_short_let_rate) as whole_home_short_lets_per_long_term_empty_home
from rated
