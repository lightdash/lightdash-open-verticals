-- Every published crime is in the fact once: totals by month and crime type equal staging, including
-- crimes with no location and crimes in areas whose own force did not publish.
{%- set fact_sql -%}
select month, crime_type, crimes from {{ ref('fct_crime') }}
{%- endset -%}
{%- set staged_sql -%}
select month, crime_type, crimes from {{ ref('stg_police_crime') }}
{%- endset -%}
{{ totals_that_differ(fact_sql, staged_sql, ['month', 'crime_type'], ['crimes']) }}
