{# "2004 Q1" -> the first day of that quarter #}
{% macro quarter_start(label) -%}
date(cast(regexp_extract({{ label }}, r'^(\d{4})') as int64),
     (cast(regexp_extract({{ label }}, r'Q([1-4])$') as int64) - 1) * 3 + 1, 1)
{%- endmacro %}

{# "Dec-04" -> the first day of that month #}
{% macro month_start_from_mon_yy(label) -%}
parse_date('%b-%y', {{ label }})
{%- endmacro %}

{# The publisher's supplier names differ between charts. One spelling each. #}
{% macro supplier_name(name) -%}
case trim({{ name }})
    when 'EON' then 'E.ON'
    when 'E.ON Next' then 'E.ON'
    when 'EDF Energy' then 'EDF'
    when 'OVO Energy' then 'OVO'
    when 'ScottishPower' then 'Scottish Power'
    when 'Small Suppliers' then 'Small suppliers'
    else trim({{ name }})
end
{%- endmacro %}
