{% macro council_tax_stock_fact(relation, table_name, staged_categories, cell_categories, cells) %}
{#
    Shared by the three Valuation Office stock facts. Turns a wide staged table (one count
    column per cell) into one row per area, category and cell, with the count in dwellings.
    cells is a list of {column, labels}, where labels gives a value for every name in
    cell_categories. Empty (suppressed or not applicable) counts are left out, never zeros.
    is_total is true when any category is All: a published total of other rows, so a sum over
    rows with is_total false counts every dwelling once (up to the publisher's rounding to 10).
    Every geography level is kept: filter to one area_level before summing. The stock is a
    snapshot at 31 March of the edition's year, taken from the load log.
#}
with snapshot as (
    select
        date(safe_cast(left(edition, 4) as int64), 3, 31) as snapshot_date,
        left(edition, 4) as edition_year
    from {{ ref('stg_load_log') }}
    where table_name = '{{ table_name }}' and status = 'success'
    qualify row_number() over (order by loaded_at desc) = 1
),

cells as (
    select
        staged.geography,
        staged.area_code,
        staged.billing_authority_code,
        staged.area_name,
        staged.area_level,
        snapshot.snapshot_date,
        snapshot.snapshot_date as period_start,
        'day' as period_type,
        snapshot.edition_year as period_label,
        {% for category in staged_categories -%}
        staged.{{ category }},
        {% endfor -%}
        {% for category in cell_categories -%}
        cell.{{ category }},
        {% endfor -%}
        'All' in ({% for category in staged_categories + cell_categories %}{% if not loop.first %}, {% endif %}{{ 'staged.' if category in staged_categories else 'cell.' }}{{ category }}{% endfor %}) as is_total,
        cell.dwellings
    from {{ relation }} staged
    cross join snapshot
    cross join unnest([
        {%- for c in cells %}
        struct({% for category in cell_categories %}'{{ c.labels[category] }}' as {{ category }}, {% endfor %}staged.{{ c.column }} as dwellings){% if not loop.last %},{% endif %}
        {%- endfor %}
    ]) cell
    where cell.dwellings is not null
),

placed as (
    {{ place_in_current_authority('cells') }}
)

{{ sum_into_current_authority(
    'placed',
    keys=['geography', 'snapshot_date', 'period_start', 'period_type', 'period_label'] + staged_categories + cell_categories + ['is_total'],
    measures=['dwellings'],
    published=['area_code_published', 'billing_authority_code']
) }}
{% endmacro %}
