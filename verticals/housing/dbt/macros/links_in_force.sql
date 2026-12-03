{% macro links_in_force(changes) %}
{#- The links between local authority codes that have already taken effect. A link dated after today is a planned reorganisation that has not happened, so it is ignored. -#}
select distinct old_code, new_code, effective_date
from {{ changes }}
where old_code is not null and new_code is not null and old_code != new_code
  and effective_date <= current_date()
{% endmacro %}
