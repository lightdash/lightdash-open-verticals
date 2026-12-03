-- One row per local authority and property type (four types plus 'All homes'): what a
-- landlord pays, what the rent brings in and how prices and rents have moved over five years.
-- Prices are the official index's average prices, rents the ONS average private rents, each
-- averaged over the same latest 12 months (the newest 12 that both sources publish) and over
-- the 12 months five years before. A figure is empty unless all 12 months are published.
-- gross_rental_yield is a year's rent over the price, before every cost. The mortgage rate is
-- UK-wide: the same value on every row, never to be summed. Resales are standard sales of the
-- four house types in the 36 months to the same end month where the home's earlier sale is
-- also on record; 'All homes' adds the four types up.
with bounds as (
    select least(
        (select max(month) from {{ ref('fct_house_price_index') }} where is_england_wales_local_authority),
        (select max(period_start) from {{ ref('fct_rents') }} where area_level = 'local_authority' and not is_predecessor_area)
    ) as end_month
),
price_months as (
    select
        hpi.area_code as local_authority_code,
        if(hpi.month > date_sub(bounds.end_month, interval 12 month), 'latest', 'earlier') as window_name,
        hpi.average_price, hpi.flat_price, hpi.terraced_price, hpi.semi_detached_price, hpi.detached_price
    from {{ ref('fct_house_price_index') }} hpi
    cross join bounds
    where hpi.is_england_wales_local_authority
      and (
          hpi.month between date_sub(bounds.end_month, interval 11 month) and bounds.end_month
          or hpi.month between date_sub(bounds.end_month, interval 71 month) and date_sub(bounds.end_month, interval 60 month)
      )
),
prices as (
    select local_authority_code, window_name, property_type, if(count(price) = 12, avg(price), null) as price_gbp
    from price_months
    unpivot include nulls (price for property_type in (
        average_price as 'All homes', flat_price as 'Flat or maisonette', terraced_price as 'Terraced',
        semi_detached_price as 'Semi-detached', detached_price as 'Detached'
    ))
    group by 1, 2, 3
),
rent_months as (
    select
        rents.local_authority_code,
        if(rents.period_start > date_sub(bounds.end_month, interval 12 month), 'latest', 'earlier') as window_name,
        rents.average_rent_gbp, rents.average_rent_flat_or_maisonette_gbp, rents.average_rent_terraced_gbp,
        rents.average_rent_semi_detached_gbp, rents.average_rent_detached_gbp
    from {{ ref('fct_rents') }} rents
    cross join bounds
    where rents.area_level = 'local_authority'
      and not rents.is_predecessor_area
      and (
          rents.period_start between date_sub(bounds.end_month, interval 11 month) and bounds.end_month
          or rents.period_start between date_sub(bounds.end_month, interval 71 month) and date_sub(bounds.end_month, interval 60 month)
      )
),
rents as (
    select local_authority_code, window_name, property_type, if(count(rent) = 12, avg(rent), null) as rent_gbp
    from rent_months
    unpivot include nulls (rent for property_type in (
        average_rent_gbp as 'All homes', average_rent_flat_or_maisonette_gbp as 'Flat or maisonette',
        average_rent_terraced_gbp as 'Terraced', average_rent_semi_detached_gbp as 'Semi-detached',
        average_rent_detached_gbp as 'Detached'
    ))
    group by 1, 2, 3
),
resales_by_type as (
    select
        sales.local_authority_code,
        if(sales.property_type = 'Flat', 'Flat or maisonette', sales.property_type) as property_type,
        count(*) as resales,
        countif(sales.price_gbp < sales.previous_price_gbp) as resales_at_a_loss
    from {{ ref('fct_sales') }} sales
    cross join bounds
    where sales.has_geography
      and sales.sale_category = 'Standard'
      and sales.property_type in ('Flat', 'Terraced', 'Semi-detached', 'Detached')
      and sales.previous_price_gbp > 0
      and sales.sale_month between date_sub(bounds.end_month, interval 35 month) and bounds.end_month
    group by 1, 2
),
resales as (
    select * from resales_by_type
    union all
    select local_authority_code, 'All homes', sum(resales), sum(resales_at_a_loss) from resales_by_type group by 1
),
mortgage_rate as (
    select fixed_5yr_75ltv as mortgage_rate_5yr_fixed_pct, format_date('%B %Y', period_start) as mortgage_rate_month_label
    from {{ ref('fct_interest_rates') }}
    where fixed_5yr_75ltv is not null
    qualify row_number() over (order by period_start desc) = 1
),
spine as (
    select la.local_authority_code, property_type, property_type_order
    from {{ ref('dim_local_authority') }} la
    cross join unnest([
        struct('All homes' as property_type, 1 as property_type_order),
        struct('Flat or maisonette', 2), struct('Terraced', 3), struct('Semi-detached', 4), struct('Detached', 5)
    ])
    -- sales and rents here are England and Wales only
    where la.country in ('England', 'Wales')
),
joined as (
    select
        spine.local_authority_code,
        spine.property_type,
        spine.property_type_order,
        price_now.price_gbp as average_price_gbp,
        rent_now.rent_gbp as average_monthly_rent_gbp,
        price_then.price_gbp as average_price_5_years_earlier_gbp,
        rent_then.rent_gbp as average_monthly_rent_5_years_earlier_gbp,
        coalesce(resales.resales, 0) as resales,
        coalesce(resales.resales_at_a_loss, 0) as resales_at_a_loss
    from spine
    left join prices price_now
        on price_now.local_authority_code = spine.local_authority_code and price_now.property_type = spine.property_type and price_now.window_name = 'latest'
    left join prices price_then
        on price_then.local_authority_code = spine.local_authority_code and price_then.property_type = spine.property_type and price_then.window_name = 'earlier'
    left join rents rent_now
        on rent_now.local_authority_code = spine.local_authority_code and rent_now.property_type = spine.property_type and rent_now.window_name = 'latest'
    left join rents rent_then
        on rent_then.local_authority_code = spine.local_authority_code and rent_then.property_type = spine.property_type and rent_then.window_name = 'earlier'
    left join resales
        on resales.local_authority_code = spine.local_authority_code and resales.property_type = spine.property_type
),
measured as (
    select
        *,
        safe_divide(12 * average_monthly_rent_gbp, average_price_gbp) as gross_rental_yield,
        pow(safe_divide(average_price_gbp, average_price_5_years_earlier_gbp), 1 / 5) - 1 as annual_price_growth_5yr,
        pow(safe_divide(average_monthly_rent_gbp, average_monthly_rent_5_years_earlier_gbp), 1 / 5) - 1 as annual_rent_growth_5yr
    from joined
)
select
    measured.local_authority_code,
    measured.property_type,
    measured.property_type_order,
    concat('12 months to ', format_date('%B %Y', bounds.end_month)) as period_label,
    measured.average_price_gbp,
    measured.average_monthly_rent_gbp,
    measured.gross_rental_yield,
    measured.average_price_5_years_earlier_gbp,
    measured.average_monthly_rent_5_years_earlier_gbp,
    measured.annual_price_growth_5yr,
    measured.annual_rent_growth_5yr,
    measured.gross_rental_yield + measured.annual_price_growth_5yr as yield_plus_price_growth,
    mortgage_rate.mortgage_rate_5yr_fixed_pct,
    mortgage_rate.mortgage_rate_month_label,
    100 * measured.gross_rental_yield - mortgage_rate.mortgage_rate_5yr_fixed_pct as yield_minus_mortgage_rate_points,
    measured.resales,
    measured.resales_at_a_loss,
    concat('36 months to ', format_date('%B %Y', bounds.end_month)) as resale_period_label
from measured
cross join bounds
cross join mortgage_rate
