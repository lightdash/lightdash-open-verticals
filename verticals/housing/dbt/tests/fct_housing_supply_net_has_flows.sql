-- From 2012-13 every placed authority has both the net figure (table 122) and the main flows
-- (table 123), or neither. Known exceptions: in 2012-13 table 123 still publishes East
-- Hertfordshire and Gateshead under their old codes, which split and cannot be placed, so the
-- placed rows under the new codes have the net figure only.
{%- set exceptions = [('2012-13', 'E07000242'), ('2012-13', 'E08000037')] %}
select period_label, local_authority_code, area_name, net_additional_dwellings, new_build_completions
from {{ ref('fct_housing_supply') }}
where local_authority_code is not null
  and period_start >= '2012-04-01'
  and (net_additional_dwellings is null) != (new_build_completions is null)
  and concat(period_label, ' ', local_authority_code) not in (
    {%- for year, code in exceptions %}'{{ year }} {{ code }}'{% if not loop.last %}, {% endif %}{% endfor -%}
  )

union all

-- an exception that no longer happens should be taken off the list
select expected.period_label, expected.local_authority_code, 'listed exception not found', null, null
from unnest([
    {%- for year, code in exceptions %}struct('{{ year }}' as period_label, '{{ code }}' as local_authority_code){% if not loop.last %}, {% endif %}{% endfor -%}
]) expected
left join {{ ref('fct_housing_supply') }} fact
    on fact.period_label = expected.period_label
    and fact.local_authority_code = expected.local_authority_code
    and (fact.net_additional_dwellings is null) != (fact.new_build_completions is null)
where fact.local_authority_code is null
