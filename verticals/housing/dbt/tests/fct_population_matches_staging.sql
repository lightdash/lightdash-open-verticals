-- Every staged estimate, area and neighbourhood, is in the fact once with its value unchanged: nothing is
-- summed into today's authorities, since population is never added across areas, levels or years.
{%- set fact_sql -%}
select period_start, area_code_published as area_code, population from {{ ref('fct_population') }}
{%- endset -%}
{%- set staged_sql -%}
select period_start, area_code, population from {{ ref('stg_population_local_authority') }}
union all
select period_start, lsoa_code as area_code, population from {{ ref('stg_population_lsoa') }}
{%- endset -%}
{{ rows_that_differ(fact_sql, staged_sql, ['period_start', 'area_code'], ['population']) }}
