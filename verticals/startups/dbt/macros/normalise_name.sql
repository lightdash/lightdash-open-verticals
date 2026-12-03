{#- A company name reduced for matching across sources: lower case, letters and digits only, and a trailing
    "ai", "hq", "inc", "labs", "app" or "io" removed, so "Depict.ai", "Depict AI" and "depict" all become "depict". -#}
{% macro normalise_name(column) -%}
regexp_replace(regexp_replace(lower({{ column }}), r'[^a-z0-9]', ''), r'(ai|hq|inc|labs|app|io)$', '')
{%- endmacro %}
