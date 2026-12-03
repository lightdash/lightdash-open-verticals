{# Black Friday in `year`: the day after the fourth Thursday of November. #}
{% macro black_friday(year) -%}
date_add(date({{ year }}, 11, 1), interval mod(5 - extract(dayofweek from date({{ year }}, 11, 1)) + 7, 7) + 22 day)
{%- endmacro %}

{# The Christmas a day belongs to: July to December belong to that year's Christmas, January to June to the one before. #}
{% macro christmas_season(day) -%}
if(extract(month from {{ day }}) <= 6, extract(year from {{ day }}) - 1, extract(year from {{ day }}))
{%- endmacro %}
