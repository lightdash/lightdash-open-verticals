-- Nothing lost or counted twice: by area level and month, the fact's total equals staging's.
{{ totals_that_differ(
    'select area_level, period_start, sales_volume from ' ~ ref('fct_repossession_sales'),
    'select area_level, period_start, sales_volume from ' ~ ref('stg_hpi_repossessions'),
    ['area_level', 'period_start'],
    ['sales_volume']
) }}
