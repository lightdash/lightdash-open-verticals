-- Nothing lost or counted twice: by area level and quarter, every count's total in the fact
-- equals staging's.
{%- set columns = planning_application_columns() -%}
{%- set staged -%}
select area_level, period_label
    {%- for staged_name, fact_name in columns.items() %}, {{ staged_name }} as {{ fact_name }}{% endfor %}
from {{ ref('stg_planning_decisions') }}
{%- endset -%}
{{ totals_that_differ(
    'select area_level, period_label, ' ~ (columns.values() | join(', ')) ~ ' from ' ~ ref('fct_planning_applications'),
    staged,
    ['area_level', 'period_label'],
    columns.values() | list
) }}
