-- Nothing lost or counted twice: by area level and quarter, the fact's total equals staging's.
{{ totals_that_differ(
    'select area_level, period_label, value from ' ~ ref('fct_possessions'),
    'select area_level, period_label, value from ' ~ ref('stg_moj_possessions'),
    ['area_level', 'period_label'],
    ['value']
) }}
