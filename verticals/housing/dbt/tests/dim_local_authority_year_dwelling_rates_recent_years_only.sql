-- The dwelling stock is a 2026 snapshot, so the hub's rates per 1,000 dwellings are given only
-- for the two most recent complete calendar years (all 12 months of sales, all four quarters of
-- possessions) and are empty in every other year. In those years every authority has a sales
-- rate (all have sales and a stock count), and a possession rate wherever it has placed
-- possession rows. Each equals the fact's count over the snapshot stock.
with complete_sales_years as (
    select extract(year from sale_month) as year
    from {{ ref('fct_sales') }}
    group by 1
    having count(distinct sale_month) = 12
    qualify dense_rank() over (order by year desc) <= 2
),

complete_possession_years as (
    select extract(year from period_start) as year
    from {{ ref('fct_possessions') }}
    group by 1
    having count(distinct period_start) = 4
    qualify dense_rank() over (order by year desc) <= 2
),

sales as (
    select local_authority_code, extract(year from sale_date) as year, count(*) as sales_count
    from {{ ref('fct_sales') }}
    where has_geography
    group by 1, 2
),

possessions as (
    select
        local_authority_code,
        extract(year from period_start) as year,
        coalesce(sum(if(possession_type != 'Other' and possession_action = 'Claims', value, null)), 0) as claims
    from {{ ref('fct_possessions') }}
    where local_authority_code is not null
    group by 1, 2
),

stock as (
    select local_authority_code, dwellings
    from {{ ref('fct_council_tax_stock') }}
    where local_authority_code is not null and band = 'All'
)

select hub.local_authority_code, hub.year, hub.sales_per_1000_dwellings, hub.possession_claims_per_1000_dwellings
from {{ ref('dim_local_authority_year') }} hub
left join complete_sales_years s on s.year = hub.year
left join complete_possession_years p on p.year = hub.year
left join sales on sales.local_authority_code = hub.local_authority_code and sales.year = hub.year
left join possessions on possessions.local_authority_code = hub.local_authority_code and possessions.year = hub.year
left join stock on stock.local_authority_code = hub.local_authority_code
join {{ ref('dim_local_authority') }} authorities on authorities.local_authority_code = hub.local_authority_code
where if(
        -- Scotland's and Northern Ireland's councils have no sales or stock in these sources
        s.year is null or authorities.country not in ('England', 'Wales'),
        hub.sales_per_1000_dwellings is not null,
        hub.sales_per_1000_dwellings is null
        or abs(hub.sales_per_1000_dwellings - 1000 * sales.sales_count / stock.dwellings) > 1e-9
    )
   or if(
        p.year is null or stock.dwellings is null or possessions.local_authority_code is null,
        hub.possession_claims_per_1000_dwellings is not null,
        hub.possession_claims_per_1000_dwellings is null
        or abs(hub.possession_claims_per_1000_dwellings - 1000 * possessions.claims / stock.dwellings) > 1e-9
    )

union all

-- the two years must exist, and possession rates must not be empty everywhere in them
select null, null, null, null
from (select 1)
where (select count(*) from complete_sales_years) != 2
   or (select count(*) from complete_possession_years) != 2
   or (
       select count(possession_claims_per_1000_dwellings)
       from {{ ref('dim_local_authority_year') }}
       where year in (select year from complete_possession_years)
   ) = 0
