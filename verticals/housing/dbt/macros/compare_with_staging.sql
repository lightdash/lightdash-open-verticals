{% macro rows_that_differ(fact_sql, staged_sql, keys, values, tolerance=0) %}
{#-
    Compares two queries row by row on keys (nulls match nulls) and returns one row per
    difference: a key on one side only, or a value that differs by more than tolerance (or is
    null on one side only). A first row reports when the two row counts differ. Keys are shown
    as one JSON string so the output has the same shape for every caller.
#}
with fact as ({{ fact_sql }}),

staged as ({{ staged_sql }}),

joined as (
    select
        to_json_string(struct(
            {%- for key in keys %}coalesce(fact.{{ key }}, staged.{{ key }}) as {{ key }}{% if not loop.last %}, {% endif %}{% endfor -%}
        )) as row_key,
        fact._present as in_fact,
        staged._present as in_staged,
        {% for value in values -%}
        fact.{{ value }} as fact_{{ value }},
        staged.{{ value }} as staged_{{ value }}{% if not loop.last %},{% endif %}
        {% endfor %}
    from (select *, true as _present from fact) fact
    full outer join (select *, true as _present from staged) staged
        on {% for key in keys %}coalesce(cast(fact.{{ key }} as string), '~null~') = coalesce(cast(staged.{{ key }} as string), '~null~'){% if not loop.last %}
        and {% endif %}{% endfor %}
)

select 'row count' as problem, '' as row_key, cast((select count(*) from fact) as string) as fact_value, cast((select count(*) from staged) as string) as staged_value
from (select 1)
where (select count(*) from fact) != (select count(*) from staged)

union all

select 'only in staging', row_key, null, null from joined where in_fact is not true

union all

select 'only in the fact', row_key, null, null from joined where in_staged is not true

{% for value in values %}
union all

select 'differs: {{ value }}', row_key, cast(fact_{{ value }} as string), cast(staged_{{ value }} as string)
from joined
where in_fact and in_staged
  and (
    (fact_{{ value }} is null) != (staged_{{ value }} is null)
    or abs(fact_{{ value }} - staged_{{ value }}) > {{ tolerance }}
  )
{% endfor %}
{% endmacro %}


{% macro totals_that_differ(fact_sql, staged_sql, keys, measures, tolerance=0) %}
{#- Sums every measure by keys on both sides and returns the totals that differ (see rows_that_differ). -#}
{%- set fact_totals -%}
select {% for key in keys %}{{ key }}, {% endfor %}{% for m in measures %}sum({{ m }}) as {{ m }}{% if not loop.last %}, {% endif %}{% endfor %}
from ({{ fact_sql }}) as fact_rows
group by {% for key in keys %}{{ key }}{% if not loop.last %}, {% endif %}{% endfor %}
{%- endset -%}
{%- set staged_totals -%}
select {% for key in keys %}{{ key }}, {% endfor %}{% for m in measures %}sum({{ m }}) as {{ m }}{% if not loop.last %}, {% endif %}{% endfor %}
from ({{ staged_sql }}) as staged_rows
group by {% for key in keys %}{{ key }}{% if not loop.last %}, {% endif %}{% endfor %}
{%- endset -%}
{{ rows_that_differ(fact_totals, staged_totals, keys, measures, tolerance) }}
{% endmacro %}


{% macro pivoted_values_that_differ(fact, staged, keys, measures, keys_need_a_value=false) %}
{#-
    For a fact that turns a long staged model (one row per measure, in measure and value) into
    one column per measure. keys maps each staged key to its fact column, measures maps each
    staged measure to its fact column. Returns every value that differs (compared as long rows,
    leaving out empty values) and, when it differs, the fact's row count against the number of
    distinct staged keys, so a fact that grouped or averaged rows fails. With keys_need_a_value,
    only staged keys with at least one value count (for a fact that drops all-empty rows).
#}
{%- set fact_sql -%}
select {% for staged_key, fact_key in keys.items() %}fact.{{ fact_key }} as {{ staged_key }}, {% endfor %}cell.measure, cell.value
from {{ fact }} fact
cross join unnest([
    {%- for staged_measure, column in measures.items() %}struct('{{ staged_measure }}' as measure, fact.{{ column }} as value){% if not loop.last %}, {% endif %}{% endfor -%}
]) cell
where cell.value is not null
{%- endset -%}
{%- set staged_sql -%}
select {% for staged_key in keys %}{{ staged_key }}, {% endfor %}measure, value
from {{ staged }}
where value is not null
{%- endset -%}
{{ rows_that_differ(fact_sql, staged_sql, (keys.keys() | list) + ['measure'], ['value']) }}

union all

select 'fact rows against distinct staged keys', '', cast(counts.fact_rows as string), cast(counts.staged_keys as string)
from (
    select
        (select count(*) from {{ fact }}) as fact_rows,
        (select count(*) from (select distinct {{ keys.keys() | join(', ') }} from {{ staged }}{% if keys_need_a_value %} where value is not null{% endif %})) as staged_keys
) counts
where counts.fact_rows != counts.staged_keys
{% endmacro %}
