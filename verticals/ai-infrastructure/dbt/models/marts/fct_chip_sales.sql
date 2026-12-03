-- AI chips sold each calendar quarter, one row per chip and quarter, from Epoch AI. Add rows up freely: each chip
-- is counted once in each quarter. Low and high are Epoch's 5th and 95th percentiles.
select
    concat(sales.designer, '-', sales.chip_type, '-', cast(sales.quarter as string)) as chip_sale_id,
    sales.quarter,
    extract(year from sales.quarter) as year,
    sales.designer,
    companies.ticker,
    sales.chip_type,
    case
        when sales.designer in ('Huawei', 'Cambricon') then 'Chinese chips'
        when sales.designer = 'Nvidia' then 'Nvidia'
        when sales.designer = 'AMD' then 'AMD'
        else 'Cloud companies\' own chips'
    end as designer_group,
    sales.is_incomplete,
    sales.quarter <= reported.last_reported_quarter as is_reported_quarter,
    sales.units,
    sales.units_low,
    sales.units_high,
    sales.h100_equivalents,
    sales.h100_equivalents_low,
    sales.h100_equivalents_high,
    sales.power_mw,
    sales.chip_cost_usd,
    sales.cost_usd
from {{ ref('stg_epoch_chip_sales') }} sales
-- The last quarter Epoch has counted in full: it has ended and no row in it or before it is marked incomplete, apart
-- from the first year, when some chips were only starting to be counted.
cross join (
    select max(quarter) as last_reported_quarter
    from (
        select quarter, logical_or(is_incomplete) as is_incomplete
        from {{ ref('stg_epoch_chip_sales') }}
        where date_add(quarter, interval 3 month) <= current_date()
        group by quarter
    )
    where quarter < coalesce((select min(quarter) from {{ ref('stg_epoch_chip_sales') }} where is_incomplete and quarter >= '2023-01-01'), date '2100-01-01')
) reported
left join {{ ref('companies') }} companies on sales.designer = companies.epoch_short_name
