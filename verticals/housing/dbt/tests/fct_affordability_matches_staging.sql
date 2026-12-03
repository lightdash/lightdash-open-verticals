-- Prices, earnings and ratios are not additive: one fact row per staged area and year, every
-- value unchanged.
{{ pivoted_values_that_differ(
    ref('fct_affordability'),
    ref('stg_ons_affordability'),
    {'area_code': 'area_code_published', 'area_name': 'area_name', 'period_label': 'period_label'},
    {
        'median_price': 'median_price_gbp',
        'median_earnings': 'median_earnings_gbp',
        'median_ratio': 'median_ratio',
        'lower_quartile_price': 'lower_quartile_price_gbp',
        'lower_quartile_earnings': 'lower_quartile_earnings_gbp',
        'lower_quartile_ratio': 'lower_quartile_ratio',
    }
) }}
