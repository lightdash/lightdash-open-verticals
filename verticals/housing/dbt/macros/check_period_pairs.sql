{% macro check_period_pairs(pairs) %}
{#-
    Each pair says: in this staged model, the publisher's period label should become
    this period_start and period_type. A label may sit on more than one row (the Bank
    of England dates), so a pair passes when any row matches. Returns every pair with
    no matching row, so the labels must be real ones from the data.
-#}
{%- set models = pairs | map(attribute='model') | unique | list -%}
with expected as (
    {% for p in pairs -%}
    select '{{ p.model }}' as model, '{{ p.label }}' as label, date '{{ p.start }}' as expected_start, '{{ p.type }}' as expected_type
    {% if not loop.last %}union all{% endif %}
    {% endfor -%}
),

actual as (
    {% for m in models -%}
    select distinct '{{ m }}' as model, period_label as label, period_start, period_type
    from {{ ref(m) }}
    where period_label in (
        {%- for p in pairs if p.model == m -%}'{{ p.label }}'{% if not loop.last %}, {% endif %}{%- endfor -%}
    )
    {% if not loop.last %}union all{% endif %}
    {% endfor -%}
)

select expected.model, expected.label, expected.expected_start, expected.expected_type
from expected
left join actual
    on actual.model = expected.model
    and actual.label = expected.label
    and actual.period_start = expected.expected_start
    and actual.period_type = expected.expected_type
where actual.model is null
{% endmacro %}
