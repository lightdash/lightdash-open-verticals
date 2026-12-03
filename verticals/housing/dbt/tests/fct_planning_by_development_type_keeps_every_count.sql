-- Nothing lost or counted twice: by area level, quarter and development type, the fact's
-- decisions and granted totals equal staging's.
{%- set staged -%}
select area_level, period_label, development_type,
    if(measure = 'decisions', value, null) as decisions,
    if(measure = 'granted', value, null) as granted
from {{ ref('stg_planning_decisions_by_type') }}
{%- endset -%}
{{ totals_that_differ(
    'select area_level, period_label, development_type, decisions, granted from ' ~ ref('fct_planning_by_development_type'),
    staged,
    ['area_level', 'period_label', 'development_type'],
    ['decisions', 'granted']
) }}
