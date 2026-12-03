{% macro current_fiscal_year() -%}
    extract(year from date_add(current_date(), interval 3 month))
{%- endmacro %}
