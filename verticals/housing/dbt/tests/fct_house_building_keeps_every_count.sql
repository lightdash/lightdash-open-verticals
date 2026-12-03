-- Nothing lost or counted twice: by area level, period, tenure and stage, the fact's total
-- equals staging's.
{{ totals_that_differ(
    'select area_level, period_label, tenure, stage, value from ' ~ ref('fct_house_building'),
    'select area_level, period_label, tenure, stage, value from ' ~ ref('stg_house_building'),
    ['area_level', 'period_label', 'tenure', 'stage'],
    ['value']
) }}
