-- Planning application statistics (PS1) for district planning authorities in England, one row
-- per current authority and calendar quarter, with every count the file carries. Counts are
-- additive, so rows published for an abolished authority are summed into today's authority.
-- applications_at_beginning_of_the_quarter and applications_at_end_of_the_quarter are stocks:
-- they add across authorities but not across quarters. application_decisions_delegated is
-- part of applications_decided, not beside it: never add the two. PS1 has no count of applications
-- granted, so there is no share granted here: take it from fct_planning_by_development_type
-- (grand_total granted over decisions). Old ministry codes with no link (T0633), national
-- parks, development corporations and parts of authorities stay as published with no
-- local_authority_code: sum one area_level at a time.
-- depends_on: {{ ref('stg_planning_decisions') }}
{%- set columns = planning_application_columns() %}
with staged as (
    select
        area_code,
        area_name,
        area_level,
        period_start,
        period_type,
        period_label,
        {% for staged_name, fact_name in columns.items() -%}
        {{ staged_name }} as {{ fact_name }}{% if not loop.last %},{% endif %}
        {% endfor %}
    from {{ ref('stg_planning_decisions') }}
),

placed as (
    {{ place_in_current_authority('staged') }}
)

{{ sum_into_current_authority(
    'placed',
    keys=['period_start', 'period_type', 'period_label'],
    measures=columns.values() | list
) }}
