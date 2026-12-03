-- One row per 2021 neighbourhood with the Census 2021 counts that dim_neighbourhood shows, pivoted from the long
-- staging table. Each group (tenure, household composition, age, occupation, bedrooms) comes from one topic
-- summary table only, with that table's own published total, because ONS perturbs counts so totals differ
-- slightly between tables. A part that adds several published categories (age bands, occupation groups 1 to 3)
-- sums them within the table. The groups are defined once, in the census_groups macro.
{%- set groups = census_groups() %}
{%- set measures = [] %}
{%- for g in groups %}
    {%- do measures.append(g.total_measure) %}
    {%- for part, parts in g.parts.items() %}{% for m in parts %}{% do measures.append(m) %}{% endfor %}{% endfor %}
{%- endfor %}
select
    lsoa_code,
{%- for g in groups %}
    sum(if(measure = '{{ g.total_measure }}', value, null)) as {{ g.total }},
    {%- for part, parts in g.parts.items() %}
    sum(if(measure in ('{{ parts | join("', '") }}'), value, null)) as {{ part }},
    {%- endfor %}
{%- endfor %}
from {{ ref('stg_census_2021') }}
where measure in ('{{ measures | unique | join("', '") }}')
group by lsoa_code
