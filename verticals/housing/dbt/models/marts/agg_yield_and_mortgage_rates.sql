-- One row per area and month from January 2015: England and Wales together, each country and
-- the nine English regions. The gross yield (a year's ONS average rent over the official
-- index's average price, before every cost) is worked out for each local authority and month,
-- and the area's figure is the middle authority's: the median, so a few large rental markets
-- do not pull it. A published national rent over a national price would read higher, because
-- rented homes are concentrated in dearer places than the homes that sell. Beside it, the Bank
-- of England's quoted mortgage rates and Bank Rate, which are UK-wide: the same value on every
-- area's row for a month, never to be summed.
with authority_yields as (
    select
        rents.period_start as month,
        la.region_name,
        la.country,
        safe_divide(12 * rents.average_rent_gbp, hpi.average_price) as gross_rental_yield
    from {{ ref('fct_rents') }} rents
    join {{ ref('fct_house_price_index') }} hpi
        on hpi.area_code = rents.local_authority_code and hpi.month = rents.period_start and hpi.is_england_wales_local_authority
    join {{ ref('dim_local_authority') }} la on la.local_authority_code = rents.local_authority_code
    where rents.area_level = 'local_authority'
      and not rents.is_predecessor_area
      and rents.average_rent_gbp is not null
      and hpi.average_price is not null
),
areas as (
    select month, 'England and Wales' as area_name, 'Country' as area_type, gross_rental_yield from authority_yields
    union all
    select month, country, 'Country', gross_rental_yield from authority_yields
    union all
    select month, region_name, 'Region', gross_rental_yield from authority_yields where country = 'England'
),
medians as (
    select
        area_name,
        area_type,
        month,
        count(*) as local_authorities,
        approx_quantiles(gross_rental_yield, 100)[offset(50)] as gross_rental_yield
    from areas
    group by 1, 2, 3
)
select
    medians.area_name,
    medians.area_type,
    medians.month,
    medians.local_authorities,
    medians.gross_rental_yield,
    100 * medians.gross_rental_yield as gross_rental_yield_pct,
    rates.fixed_2yr_75ltv,
    rates.fixed_5yr_75ltv,
    rates.bank_rate,
    100 * medians.gross_rental_yield - rates.fixed_5yr_75ltv as yield_minus_mortgage_rate_points
from medians
left join {{ ref('fct_interest_rates') }} rates on rates.period_start = medians.month
