-- Each fuel's figures in the fact equal its staged row exactly, blanks staying blank, and the fact has one
-- row per neighbourhood and year: nothing summed, averaged or filled in when the fuels were put side by side.
{%- set measures = ['meters', 'consumption_kwh', 'mean_kwh_per_meter', 'median_kwh_per_meter'] -%}
{%- set fact_sql -%}
{%- for fuel in ['electricity', 'gas'] %}
select lsoa_code, year, '{{ fuel }}' as fuel, {% for m in measures %}{{ fuel }}_{{ m }} as {{ m }}{% if not loop.last %}, {% endif %}{% endfor %}
from {{ ref('fct_energy_consumption') }}
{% if not loop.last %}union all{% endif %}
{%- endfor %}
{%- endset -%}
{%- set staged_sql -%}
select lsoa_code, year, fuel, meters, consumption_kwh,
    mean_consumption_kwh_per_meter as mean_kwh_per_meter,
    median_consumption_kwh_per_meter as median_kwh_per_meter
from {{ ref('stg_energy_consumption_lsoa') }}
{%- endset -%}
{{ rows_that_differ(fact_sql, staged_sql, ['lsoa_code', 'year', 'fuel'], measures) }}
