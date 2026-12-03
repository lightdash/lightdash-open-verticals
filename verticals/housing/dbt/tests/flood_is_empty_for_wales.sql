-- The Environment Agency's flood file covers England only, so every Welsh neighbourhood has flood_data_published
-- false and every flood count and share empty (not zero), and every English neighbourhood has all of them filled
-- in (0 where no property is at risk).
{%- set columns = [] %}
{%- for band in ['high', 'medium', 'low', 'very_low'] %}
    {%- do columns.append('properties_at_flood_risk_' ~ band) %}
    {%- do columns.append('properties_at_flood_risk_' ~ band ~ '_share') %}
{%- endfor %}
select lsoa_code, country, flood_data_published
from {{ ref('dim_neighbourhood') }}
where flood_data_published is null
   or (country = 'Wales' and (flood_data_published or coalesce({{ columns | join(', ') }}) is not null))
   or (country = 'England' and (not flood_data_published
       {%- for column in columns %} or {{ column }} is null{% endfor %}))
