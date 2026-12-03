{% test total_rows_flagged(model, total_condition) %}
{#- is_total must be true exactly on the rows where total_condition holds: the published totals of other rows. #}
select {{ total_condition }} as should_be_total, is_total, count(*) as row_count
from {{ model }}
where is_total is null or is_total != ({{ total_condition }})
group by 1, 2
{% endtest %}


{% test parts_add_up_to_total(model, measure, group_by, total_where, parts_where, tolerance, one_sided=false, where_all='true') %}
{#
    For each group, the parts (rows matching parts_where) must add up to the published total
    (the row matching total_where), within tolerance: an SQL expression evaluated per group that
    may use parts_rows (the number of part rows) and published_rows (the number of published
    rows summed into the group, from published_row_count, which sum_into_current_authority sets
    on every row, 1 for a row that was not summed). A tolerance that comes out null fails, so a
    group can never pass by default. one_sided only checks that the parts never exceed the total,
    for tables where suppressed parts are left out. Groups with no total row are skipped; a group
    with two total rows fails.
#}
with totals_by_group as (
    select
        {% for column in group_by %}{{ column }} as group_{{ loop.index }}, {% endfor %}
        sum(if({{ total_where }}, {{ measure }}, null)) as total,
        countif({{ total_where }}) as total_rows,
        coalesce(sum(if({{ parts_where }}, {{ measure }}, null)), 0) as parts,
        countif({{ parts_where }}) as parts_rows,
        max(published_row_count) as published_rows
    from {{ model }}
    where {{ where_all }}
    group by {% for column in group_by %}{{ column }}{% if not loop.last %}, {% endif %}{% endfor %}
),

checked as (
    select *, parts - total as difference, {{ tolerance }} as allowed
    from totals_by_group
)

select *
from checked
where total_rows > 0
  and (
    total_rows > 1
    or allowed is null
    or {% if one_sided %}difference{% else %}abs(difference){% endif %} > allowed
  )
{% endtest %}
