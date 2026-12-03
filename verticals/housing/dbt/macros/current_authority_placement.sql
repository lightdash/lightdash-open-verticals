{% macro place_in_current_authority(relation) %}
{#-
    Attaches today's local authority to every row of a staged relation that has area_code,
    area_name and area_level. area_code is renamed area_code_published (kept exactly as
    published). Only rows at level local_authority are placed, through
    int_local_authority_current, and only when the code is current or maps to a current
    code: split and unmapped codes, and local authority rows with no code (no_code), keep a
    null local_authority_code. Rows at any other level have a null mapping_status.
-#}
select
    staged.* except (area_code),
    staged.area_code as area_code_published,
    if(current_lookup.mapping_status in ('current', 'mapped'), current_lookup.current_code, null) as local_authority_code,
    if(current_lookup.mapping_status in ('current', 'mapped'), current_lookup.current_name, null) as local_authority_name,
    case
        when staged.area_level != 'local_authority' then null
        when staged.area_code is null then 'no_code'
        else current_lookup.mapping_status
    end as mapping_status
from {{ relation }} staged
left join {{ ref('int_local_authority_current') }} current_lookup
    on current_lookup.published_code = staged.area_code
    and staged.area_level = 'local_authority'
{% endmacro %}


{% macro sum_into_current_authority(placed, keys, measures, published=['area_code_published'], inferred_share_of=none) %}
{#-
    For additive measures only. Takes rows from place_in_current_authority and returns one row
    per current authority and keys (period and categories): every placed row, current or
    mapped, is summed into it. The published columns of a summed row list every published
    value that went into it, comma separated; its area_name is today's name, and its
    mapping_status is inferred when any row placed by inference went into it, otherwise mapped
    when any predecessor row went into it, otherwise current. published_row_count is the number
    of published rows summed into the row (1 for a row that passes through). With
    inferred_share_of (a measure), inferred_share is the share of that measure that came from
    inferred rows: 0 on every other row. Rows that are not placed pass through unchanged, so
    totals over all rows still add up.
-#}
select
    {% for column in published -%}
    string_agg(distinct {{ column }}, ', ' order by {{ column }}) as {{ column }},
    {% endfor -%}
    any_value(local_authority_name) as area_name,
    'local_authority' as area_level,
    local_authority_code,
    case
        when logical_or(mapping_status = 'inferred') then 'inferred'
        when logical_or(mapping_status = 'mapped') then 'mapped'
        else 'current'
    end as mapping_status,
    count(*) as published_row_count,
    {% if inferred_share_of -%}
    if(
        coalesce(sum(if(mapping_status = 'inferred', {{ inferred_share_of }}, 0)), 0) = 0,
        0,
        safe_divide(sum(if(mapping_status = 'inferred', {{ inferred_share_of }}, 0)), sum({{ inferred_share_of }}))
    ) as inferred_share,
    {% endif -%}
    {% for key in keys -%}
    {{ key }},
    {% endfor -%}
    {% for measure in measures -%}
    sum({{ measure }}) as {{ measure }}{% if not loop.last %},{% endif %}
    {% endfor -%}
from {{ placed }}
where local_authority_code is not null
group by local_authority_code{% for key in keys %}, {{ key }}{% endfor %}

union all

select
    {% for column in published -%}
    {{ column }},
    {% endfor -%}
    area_name,
    area_level,
    local_authority_code,
    mapping_status,
    1 as published_row_count,
    {% if inferred_share_of -%}
    0 as inferred_share,
    {% endif -%}
    {% for key in keys -%}
    {{ key }},
    {% endfor -%}
    {% for measure in measures -%}
    {{ measure }}{% if not loop.last %},{% endif %}
    {% endfor -%}
from {{ placed }}
where local_authority_code is null
{% endmacro %}


{% test placed_only_when_status_is_placed(model) %}
{#- A row has a current local authority exactly when its mapping_status is current, mapped or inferred. -#}
select local_authority_code, mapping_status, count(*) as row_count
from {{ model }}
where (local_authority_code is not null) != coalesce(mapping_status in ('current', 'mapped', 'inferred'), false)
group by 1, 2
{% endtest %}
