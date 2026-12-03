{#- One row per decile of one nation's deprivation index: how many neighbourhoods have a price, and the exact minimum,
    quartiles, median and maximum of their median prices (agg_neighbourhood, standard sales over the latest 36 months,
    10 or more sales). percentile_cont interpolates between neighbourhoods as the boxplot convention does. Neighbourhoods
    with no price are left out. One nation per model: the English and Welsh indices are never pooled. -#}
{% macro deprivation_decile_prices(decile_column) %}
with prices as (
    select neighbourhoods.{{ decile_column }}, figures.median_price_last_36_months_gbp as price_gbp, figures.sales_period_label
    from {{ ref('dim_neighbourhood') }} neighbourhoods
    join {{ ref('agg_neighbourhood') }} figures using (lsoa_code)
    where neighbourhoods.{{ decile_column }} is not null
      and figures.median_price_last_36_months_gbp is not null
)

select distinct
    {{ decile_column }},
    count(*) over deciles as neighbourhoods_with_price,
    min(price_gbp) over deciles as min_price_gbp,
    percentile_cont(price_gbp, 0.25) over deciles as lower_quartile_price_gbp,
    percentile_cont(price_gbp, 0.5) over deciles as median_price_gbp,
    percentile_cont(price_gbp, 0.75) over deciles as upper_quartile_price_gbp,
    max(price_gbp) over deciles as max_price_gbp,
    sales_period_label
from prices
window deciles as (partition by {{ decile_column }})
{% endmacro %}
