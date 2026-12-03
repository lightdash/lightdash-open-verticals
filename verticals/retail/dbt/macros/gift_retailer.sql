{# True when a product description names something made for Christmas. #}
{% macro is_christmas_product(description) -%}
coalesce(regexp_contains(upper({{ description }}),
    r'CHRISTMAS|XMAS|ADVENT|REINDEER|SANTA|SNOWMAN|SNOWFLAKE|BAUBLE|MISTLETOE|NOEL|WREATH|STOCKING'), false)
{%- endmacro %}

{# The run-up to Christmas that both years cover in full: 3 September to 9 December, 14 whole weeks.
   The data ends on 9 December 2011, 16 days before Christmas. It starts on 1 December 2009, so 2009 has only
   the last nine days of a run-up and is left out. #}
{% macro is_run_up(days_to_christmas, year) -%}
({{ days_to_christmas }} between 16 and 113 and {{ year }} >= 2010)
{%- endmacro %}

{# Week 1 starts on 3 September, week 14 ends on 9 December. Empty outside the run-up. #}
{% macro run_up_week(days_to_christmas, year) -%}
if({{ is_run_up(days_to_christmas, year) }}, 14 - div({{ days_to_christmas }} - 16, 7), null)
{%- endmacro %}
