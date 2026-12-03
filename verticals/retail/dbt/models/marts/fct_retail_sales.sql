-- Average weekly retail sales in Great Britain by sector and month, not seasonally adjusted.
-- ONS months are reporting periods of four or five weeks, so months are compared on their average week.
with sales as (
    select
        sectors.sector,
        sectors.sector_group,
        sectors.level as sector_level,
        sectors.sort_order as sector_order,
        pounds.month_start,
        pounds.weeks,
        pounds.weekly_sales_gbp,
        pounds.weekly_sales_gbp * pounds.weeks as monthly_sales_gbp
    from {{ ref('stg_ons_pounds_values') }} pounds
    inner join {{ ref('ons_sectors') }} sectors on sectors.published_sector = pounds.published_sector
    where pounds.sheet = 'ValNSAWD'
),

years as (
    select
        sector,
        extract(year from month_start) as year,
        count(*) = 12 as is_complete_year,
        sum(monthly_sales_gbp) / sum(weeks) as year_average_weekly_sales_gbp
    from sales
    group by 1, 2
)

select
    sales.sector,
    sales.sector_group,
    sales.sector_level,
    sales.sector_order,
    sales.month_start,
    extract(year from sales.month_start) as year,
    extract(month from sales.month_start) as month_of_year,
    format_date('%B', sales.month_start) as month_name,
    sales.weeks,
    sales.weekly_sales_gbp,
    sales.monthly_sales_gbp,
    years.is_complete_year,
    if(years.is_complete_year, years.year_average_weekly_sales_gbp, null) as year_average_weekly_sales_gbp,
    if(years.is_complete_year, safe_divide(sales.weekly_sales_gbp, years.year_average_weekly_sales_gbp), null)
        as weekly_sales_vs_year_average,
    safe_divide(
        sales.weekly_sales_gbp,
        lag(sales.weekly_sales_gbp, 12) over (partition by sales.sector order by sales.month_start)
    ) - 1 as change_on_a_year_earlier,
    sales.month_start = max(sales.month_start) over () as is_latest_month,
    extract(year from sales.month_start) = max(if(years.is_complete_year, years.year, null)) over ()
        as is_latest_complete_year
from sales
inner join years
    on years.sector = sales.sector
    and years.year = extract(year from sales.month_start)
