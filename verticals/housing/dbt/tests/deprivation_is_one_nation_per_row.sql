-- English and Welsh deprivation are never on one row: every English neighbourhood has the English index and no
-- Welsh column, every Welsh one the Welsh index and no English column.
{%- set english = ['english_deprivation_decile', 'english_deprivation_rank'] %}
{%- for domain in ['income', 'employment', 'education', 'health', 'crime', 'barriers_to_housing', 'living_environment'] %}
    {%- do english.append('english_' ~ domain ~ '_deprivation_decile') %}
{%- endfor %}
{%- set welsh = ['welsh_deprivation_decile', 'welsh_deprivation_rank', 'welsh_deprivation_group'] %}
{%- for domain in ['income', 'employment', 'health', 'education', 'access_to_services', 'housing', 'community_safety', 'physical_environment'] %}
    {%- do welsh.append('welsh_' ~ domain ~ '_deprivation_rank') %}
{%- endfor %}
select lsoa_code, country, english_deprivation_decile, welsh_deprivation_decile
from {{ ref('dim_neighbourhood') }}
where (english_deprivation_decile is not null and welsh_deprivation_decile is not null)
   or (country = 'England' and (coalesce({{ welsh | join(', ') }}) is not null
       {%- for column in english %} or {{ column }} is null{% endfor %}))
   or (country = 'Wales' and (coalesce({{ english | join(', ') }}) is not null
       {%- for column in welsh %} or {{ column }} is null{% endfor %}))
   or country not in ('England', 'Wales')
