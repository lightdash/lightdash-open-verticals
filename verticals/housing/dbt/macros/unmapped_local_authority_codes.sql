{% macro unmapped_local_authority_codes(model) %}
{#-
    Three groups of local-authority-level rows in a staged model that cannot be rolled to a
    current authority: codes that are `unmapped`, codes that are `split`, and rows with no code
    at all (`no_code`, one summary row with the number of distinct names). Each has a row count.
-#}
select
    mapping.mapping_status as problem,
    staged.area_code,
    any_value(staged.area_name) as area_name,
    count(*) as row_count
from {{ model }} staged
join {{ ref('int_local_authority_current') }} mapping on mapping.published_code = staged.area_code
where staged.area_level = 'local_authority'
  and mapping.mapping_status in ('unmapped', 'split')
group by 1, 2

union all

select
    'no_code' as problem,
    cast(null as string) as area_code,
    concat(cast(count(distinct staged.area_name) as string), ' distinct names') as area_name,
    count(*) as row_count
from {{ model }} staged
where staged.area_level = 'local_authority'
  and staged.area_code is null
having count(*) > 0
{% endmacro %}
