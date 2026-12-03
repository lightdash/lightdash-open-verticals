-- Nothing lost or counted twice: by area level and year, net additional dwellings (table 122)
-- and every component of table 123 total the same in the fact as in staging.
{%- set components = housing_supply_flows() + housing_supply_permitted_development() -%}
{%- set staged -%}
select area_level, period_label, net_additional_dwellings
    {%- for c in components %}, cast(null as float64) as {{ c }}{% endfor %}
from {{ ref('stg_net_additional_dwellings') }}
union all
select area_level, period_label, cast(null as float64)
    {%- for c in components %}, if(component = '{{ c }}', value, null){% endfor %}
from {{ ref('stg_net_additional_dwellings_components') }}
{%- endset -%}
{{ totals_that_differ(
    'select area_level, period_label, net_additional_dwellings, ' ~ (components | join(', ')) ~ ' from ' ~ ref('fct_housing_supply'),
    staged,
    ['area_level', 'period_label'],
    ['net_additional_dwellings'] + components,
    tolerance=0.001
) }}
