-- Council tax bills are not additive: one fact row per staged area and year that has at least one
-- value (rows where all four measures are empty are dropped), every value unchanged.
{{ pivoted_values_that_differ(
    ref('fct_council_tax_levels'),
    ref('stg_council_tax_levels'),
    {'area_code': 'area_code_published', 'area_name': 'area_name', 'period_label': 'period_label'},
    {
        'band_d_area': 'band_d_whole_area_gbp',
        'band_d_including_parish': 'band_d_including_parish_gbp',
        'band_d_excluding_parish': 'band_d_excluding_parish_gbp',
        'average_per_dwelling': 'average_per_dwelling_gbp',
    },
    keys_need_a_value=true
) }}
