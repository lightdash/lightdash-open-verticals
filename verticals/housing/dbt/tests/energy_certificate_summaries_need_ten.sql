-- Each certificate summary rests on 10 or more homes in its own base: the median floor area on homes with a floor
-- area, the rating counts and shares on homes with a rating, the age counts and shares on homes with an age. Under
-- 10 the summary is empty; from 10 it is given. The certificate count and the three bases are always given (0 where
-- none), so a neighbourhood with 10 or more certificates but too few floor areas has a count and no median.
{%- set columns = energy_certificate_columns() %}
with problems as (
    select lsoa_code, 'energy_certificates_count' as column_name, 'is empty' as problem
    from {{ ref('dim_neighbourhood') }}
    where energy_certificates_count is null
{%- for column in columns %}
    union all
    select lsoa_code, '{{ column.name }}',
    {%- if column.base is none %}
        'base is empty'
    from {{ ref('dim_neighbourhood') }}
    where {{ column.name }} is null
    {%- else %}
        if({{ column.base }} < 10, 'given under 10', 'empty from 10')
    from {{ ref('dim_neighbourhood') }}
    where ({{ column.base }} < 10) = ({{ column.name }} is not null)
    {%- endif %}
{%- endfor %}
)

select * from problems
