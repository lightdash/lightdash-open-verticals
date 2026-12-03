-- One row per local authority, property type, year sold, year bought and whole years held: how owners who
-- sold did against what they paid. A resale is a standard sale (ordinary sales at full market
-- value) of a flat, terraced, semi-detached or detached home whose earlier sale is also in the
-- sale file (1995 onwards) and was at least a year before. Prices are as paid, not adjusted for
-- inflation, and take no account of improvements, buying and selling costs or rent received.
-- Every measure is a count or a sum of pounds, so it adds up across any grouping; shares and
-- gains are worked out from the totals in view.
select
    local_authority_code,
    if(property_type = 'Flat', 'Flat or maisonette', property_type) as property_type,
    extract(year from sale_date) as year_sold,
    extract(year from previous_sale_date) as year_bought,
    cast(floor(years_since_previous_sale) as int64) as years_held,
    count(*) as resales,
    countif(price_gbp < previous_price_gbp) as resales_at_a_loss,
    sum(price_gbp) as total_sold_for_gbp,
    sum(previous_price_gbp) as total_bought_for_gbp
from {{ ref('fct_sales') }}
where has_geography
  and sale_category = 'Standard'
  and property_type in ('Flat', 'Terraced', 'Semi-detached', 'Detached')
  and previous_price_gbp > 0
  and years_since_previous_sale >= 1
group by 1, 2, 3, 4, 5
