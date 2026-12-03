-- Electricity sold in each US state: one row per month, state and sector (homes, businesses, industry, transport and the
-- total of the four). Data centres buy electricity as businesses, so the commercial sector is where they show.
-- Sectors overlap with the total, so filter to one sector or compare sectors side by side; never add the total to the rest.
-- sales_mwh_2019_average_month is the state and sector's 2019 sales divided by twelve, so a sum of it over whole months is the
-- 2019 baseline for the same months: any group of states and whole years can be indexed to 2019 in the semantic layer.
with sales as (
    select * from {{ ref('stg_eia_electricity_sales') }}
),

newest as (
    select max(month) as newest_month from sales
),

baseline as (
    select state_code, sector, sum(sales_mwh) / 12 as sales_mwh_2019_average_month
    from sales
    where extract(year from month) = 2019
    group by 1, 2
)

select
    concat(cast(sales.month as string), '-', sales.state_code, '-', sales.sector) as electricity_sales_id,
    sales.month,
    date_trunc(sales.month, quarter) as quarter,
    date_add(date_trunc(sales.month, quarter), interval 2 month) <= newest.newest_month as is_in_whole_quarter,
    extract(year from sales.month) as year,
    date(extract(year from sales.month), 12, 1) <= newest.newest_month as is_in_whole_year,
    extract(year from sales.month) = extract(year from date_sub(date_add(newest.newest_month, interval 1 month), interval 1 year)) as is_in_latest_whole_year,
    sales.month = newest.newest_month as is_latest_month,
    date_diff(newest.newest_month, sales.month, month) < 12 as is_latest_twelve_months,
    sales.state_code,
    states.state as us_state,
    -- States where business electricity grew fastest with data centres; the rest together, so a chart by state stays readable.
    case when states.state in ('Virginia', 'Oregon', 'Texas', 'Ohio') then states.state else 'Rest of the US' end as state_group,
    sales.sector,
    case sales.sector
        when 'commercial' then 'Businesses (includes data centres)'
        when 'residential' then 'Homes'
        when 'industrial' then 'Industry'
        when 'transportation' then 'Transport'
        when 'total' then 'All sectors'
    end as sector_label,
    sales.data_status,
    sales.revenue_usd,
    sales.sales_mwh,
    sales.customers,
    sales.price_cents_per_kwh,
    baseline.sales_mwh_2019_average_month
from sales
left join {{ ref('us_states') }} states using (state_code)
left join baseline using (state_code, sector)
cross join newest
