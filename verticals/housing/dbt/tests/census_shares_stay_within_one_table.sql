-- Each census group on dim_neighbourhood comes from one topic summary table: no part is more than its group's
-- own total, the parts that do not overlap never add up to more than it, each share is the part over that total,
-- and the total is the table's published total category in staging, unchanged.
{%- set groups = census_groups() %}
with staged_totals as (
    select lsoa_code, measure, value
    from {{ ref('stg_census_2021') }}
    where measure in ({% for g in groups %}'{{ g.total_measure }}'{{ ', ' if not loop.last }}{% endfor %})
),

problems as (
{%- for g in groups %}
    select
        dim.lsoa_code,
        '{{ g.group }}' as census_group,
        case
            when staged.value is null or dim.{{ g.total }} is null or dim.{{ g.total }} != staged.value
                then 'total is not the published total'
            {%- for part in g.parts %}
            when dim.{{ part }} > dim.{{ g.total }} then '{{ part }} is more than the total'
            when abs(dim.{{ part }}_share - safe_divide(dim.{{ part }}, dim.{{ g.total }})) > 1e-12
                then '{{ part }}_share is not the part over the total'
            {%- endfor %}
            when {% for part in g.exclusive %}dim.{{ part }}{{ ' + ' if not loop.last }}{% endfor %} > dim.{{ g.total }}
                then 'separate parts add up to more than the total'
        end as problem
    from {{ ref('dim_neighbourhood') }} dim
    left join staged_totals staged
        on staged.lsoa_code = dim.lsoa_code and staged.measure = '{{ g.total_measure }}'
    {{ 'union all' if not loop.last }}
{%- endfor %}
)

select * from problems where problem is not null
