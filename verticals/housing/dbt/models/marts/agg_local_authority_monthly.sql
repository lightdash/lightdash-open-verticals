-- One row per local authority and month: what sold, and the official index beside it.
-- Counts and prices cover every registered sale, the same as the sales table.
-- standard_sales_count is kept separately because the index counts standard sales only.
-- median_price_gbp covers every sale category with an approximate median, as in stage 1; it is
-- not comparable with the ONS median. standard_sales_median_price_gbp (standard sales, exact
-- median) is the basis that matches the ONS. The ONS rent is the one published under the
-- authority's own current code (never a predecessor area's). rental_yield is twelve months'
-- rent over the standard-sales median, empty where either is missing or the median rests on
-- fewer than 10 standard sales. The Bank of England rates are
-- national: the same value on every authority row for a month, never to be summed. Every join
-- is on the row's own key, so the rows are exactly those of the sales.
with sales as (
    select
        local_authority_code,
        sale_month as month,
        count(*) as sales_count,
        countif(sale_category = 'Standard') as standard_sales_count,
        approx_quantiles(price_gbp, 100)[offset(50)] as median_price_gbp,
        sum(price_gbp) as total_sale_value_gbp,
        countif(is_new_build) as new_build_sales_count,
        logical_or(is_provisional) as is_provisional,
        logical_or(is_subject_to_revision) as is_subject_to_revision
    from {{ ref('fct_sales') }}
    where has_geography
    group by 1, 2
),

standard_medians as (
    -- standard sales with an exact median: the basis that matches the ONS median price
    select distinct
        local_authority_code,
        sale_month as month,
        percentile_cont(price_gbp, 0.5) over (partition by local_authority_code, sale_month) as standard_sales_median_price_gbp
    from {{ ref('fct_sales') }}
    where has_geography and sale_category = 'Standard'
),

own_rents as (
    select local_authority_code, period_start as month, average_rent_gbp, rent_index
    from {{ ref('fct_rents') }}
    where area_code_published = local_authority_code
)

select
    sales.local_authority_code,
    sales.month,
    sales.sales_count,
    sales.standard_sales_count,
    sales.median_price_gbp,
    sales.total_sale_value_gbp,
    sales.new_build_sales_count,
    safe_divide(sales.new_build_sales_count, sales.sales_count) as new_build_share,
    sales.is_provisional,
    sales.is_subject_to_revision,
    index.price_index,
    index.average_price as index_average_price_gbp,
    index.sales_volume as index_sales_volume,
    index.annual_change_pct as index_annual_change_pct,
    own_rents.average_rent_gbp,
    own_rents.rent_index,
    standard_medians.standard_sales_median_price_gbp,
    if(
        sales.standard_sales_count >= 10,
        safe_divide(12 * own_rents.average_rent_gbp, standard_medians.standard_sales_median_price_gbp),
        null
    ) as rental_yield,
    rates.bank_rate,
    rates.fixed_2yr_75ltv,
    rates.fixed_5yr_75ltv,
    rates.revert_to_rate
from sales
left join {{ ref('fct_house_price_index') }} index
    on index.area_code = sales.local_authority_code and index.month = sales.month
left join standard_medians
    on standard_medians.local_authority_code = sales.local_authority_code and standard_medians.month = sales.month
left join own_rents
    on own_rents.local_authority_code = sales.local_authority_code and own_rents.month = sales.month
left join {{ ref('fct_interest_rates') }} rates
    on rates.period_start = sales.month
