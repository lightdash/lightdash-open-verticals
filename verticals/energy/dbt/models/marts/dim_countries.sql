-- One row per country (and per Ember region, such as the EU), the hub that joins Ember's generation and wholesale
-- prices in the semantic layer. Names are Ember's; a country only in the price file takes its name from there.
with generation as (
    select
        country_code,
        any_value(area) as country,
        logical_or(is_region) as is_region,
        any_value(continent) as continent,
        any_value(ember_region) as ember_region,
        logical_or(is_eu_member) as is_eu_member,
        max(if(source = 'Total generation', month_start, null)) as newest_generation_month
    from {{ ref('stg_ember_generation_monthly') }}
    group by 1
),

prices as (
    select country_code, any_value(country) as country, max(month_start) as newest_price_month
    from {{ ref('stg_ember_wholesale_prices_monthly') }}
    group by 1
),

window_end as (
    -- the newest month of the UK's figures, which ends the "latest 12 months" window on every chart
    select newest_generation_month as month_start from generation where country_code = 'GBR'
),

full_year as (
    -- countries with a total for every month of that window
    select g.country_code
    from {{ ref('stg_ember_generation_monthly') }} g
    cross join window_end
    where g.source = 'Total generation'
      and g.month_start between date_sub(window_end.month_start, interval 11 month) and window_end.month_start
    group by 1
    having count(distinct g.month_start) = 12
),

latest_year as (
    -- CO2 per kWh over the latest 12 months, ranked across European countries with all 12 months, cleanest first
    select
        g.country_code,
        safe_divide(sum(g.emissions_mtco2e) * 1000, sum(g.generation_twh)) as co2_g_per_kwh_latest_12_months
    from {{ ref('stg_ember_generation_monthly') }} g
    cross join window_end
    join full_year using (country_code)
    where g.source = 'Total generation'
      and g.ember_region = 'Europe'
      and not g.is_region
      and g.month_start between date_sub(window_end.month_start, interval 11 month) and window_end.month_start
    group by 1
),

ranked as (
    select
        country_code,
        co2_g_per_kwh_latest_12_months,
        rank() over (order by co2_g_per_kwh_latest_12_months) as co2_rank_in_europe,
        count(*) over () as countries_ranked
    from latest_year
)

select
    country_code,
    coalesce(generation.country, prices.country) as country,
    coalesce(generation.is_region, false) as is_region,
    generation.continent,
    coalesce(generation.ember_region = 'Europe', prices.country_code is not null) and not coalesce(generation.is_region, false) as is_in_europe,
    coalesce(generation.is_eu_member, false) as is_eu_member,
    country_code = 'GBR' as is_uk,
    country_code = 'FRA' as is_france,
    case country_code when 'GBR' then 'United Kingdom' when 'FRA' then 'France' else 'Other countries' end as highlight,
    full_year.country_code is not null as has_latest_12_months,
    ranked.co2_g_per_kwh_latest_12_months,
    ranked.co2_rank_in_europe,
    if(ranked.co2_rank_in_europe is null, null,
        concat(
            cast(ranked.co2_rank_in_europe as string),
            case
                when mod(ranked.co2_rank_in_europe, 100) between 11 and 13 then 'th'
                when mod(ranked.co2_rank_in_europe, 10) = 1 then 'st'
                when mod(ranked.co2_rank_in_europe, 10) = 2 then 'nd'
                when mod(ranked.co2_rank_in_europe, 10) = 3 then 'rd'
                else 'th'
            end,
            ' of ', cast(ranked.countries_ranked as string)
        )) as co2_place_in_europe,
    ranked.co2_rank_in_europe = 1 as is_cleanest_in_europe,
    ranked.co2_rank_in_europe = ranked.countries_ranked as is_dirtiest_in_europe,
    generation.newest_generation_month,
    prices.newest_price_month,
    prices.country_code is not null as has_wholesale_prices
from generation
full outer join prices using (country_code)
left join full_year using (country_code)
left join ranked using (country_code)
