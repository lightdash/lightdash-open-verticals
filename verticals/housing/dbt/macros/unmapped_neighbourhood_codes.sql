{% macro unmapped_neighbourhood_codes(model, code_column='lsoa_code') %}
{#-
    Rows in a staged model whose neighbourhood code is not one of the 35,672 2021 neighbourhoods in
    int_neighbourhood_spine: one row per such code (`unmapped`), and rows with no code at all
    (`no_code`, one summary row). Each has a row count. The same shape as
    unmapped_local_authority_codes, so the counts read the same way in the build output.
-#}
select
    'unmapped' as problem,
    staged.{{ code_column }} as area_code,
    cast(null as string) as area_name,
    count(*) as row_count
from {{ model }} staged
left join {{ ref('int_neighbourhood_spine') }} spine on spine.lsoa_code = staged.{{ code_column }}
where staged.{{ code_column }} is not null
  and spine.lsoa_code is null
group by 1, 2

union all

select
    'no_code' as problem,
    cast(null as string) as area_code,
    cast(null as string) as area_name,
    count(*) as row_count
from {{ model }} staged
where staged.{{ code_column }} is null
having count(*) > 0
{% endmacro %}
