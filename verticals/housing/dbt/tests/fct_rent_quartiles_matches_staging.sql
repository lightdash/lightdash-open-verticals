-- Rent quartiles are not additive: the fact must hold every staged row once, every value unchanged.
{%- set columns = rent_quartile_columns() -%}
{%- set fact_sql -%}
select period_start, area_code_published as area_code, area_name,
    {%- for staged, fact in columns.items() %} {{ fact }} as {{ staged }}{% if not loop.last %},{% endif %}{% endfor %}
from {{ ref('fct_rent_quartiles') }}
{%- endset -%}
{%- set staged_sql -%}
select period_start, area_code, area_name, {{ columns.keys() | join(', ') }}
from {{ ref('stg_ons_rent_quartiles') }}
{%- endset -%}
{{ rows_that_differ(fact_sql, staged_sql, ['period_start', 'area_code', 'area_name'], columns.keys() | list) }}
