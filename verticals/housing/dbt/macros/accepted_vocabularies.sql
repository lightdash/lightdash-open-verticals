{% test accepted_area_level(model, column_name) %}
{#- Fails for any value outside the shared area level list in the area_levels var. -#}
select {{ column_name }} as area_level, count(*) as row_count
from {{ model }}
where {{ column_name }} is null or {{ column_name }} not in ({{ "'" ~ var('area_levels') | join("', '") ~ "'" }})
group by 1
{% endtest %}

{% test accepted_period_type(model, column_name) %}
{#- Fails for any value outside the shared period type list in the period_types var. -#}
select {{ column_name }} as period_type, count(*) as row_count
from {{ model }}
where {{ column_name }} is null or {{ column_name }} not in ({{ "'" ~ var('period_types') | join("', '") ~ "'" }})
group by 1
{% endtest %}
