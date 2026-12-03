-- Pay is not additive: one fact row per staged area and year, every value unchanged.
{{ pivoted_values_that_differ(
    ref('fct_earnings'),
    ref('stg_ashe_earnings'),
    {'area_code': 'area_code_published', 'area_name': 'area_name', 'period_label': 'period_label'},
    {'median': 'median_annual_pay_gbp', 'lower_quartile': 'lower_quartile_annual_pay_gbp'}
) }}
