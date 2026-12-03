{# The game numbers the attacking side 2 and the defending side 3. #}
{% macro side_name(column) -%}
case {{ column }} when 2 then 'T' when 3 then 'CT' end
{%- endmacro %}

{# The words shown to people who do not know the game. #}
{% macro side_label(column) -%}
case {{ column }} when 'T' then 'Attackers (T)' when 'CT' then 'Defenders (CT)' end
{%- endmacro %}

{# The game names places like "BombsiteA" and "CTSpawn". This spaces the words: "Bombsite A", "CT Spawn". #}
{% macro area_name(column) -%}
replace(regexp_replace(regexp_replace(nullif({{ column }}, ''), r'([a-z])([A-Z])', r'\1 \2'), r'([A-Z])([A-Z][a-z])', r'\1 \2'), 'Topof', 'Top of')
{%- endmacro %}
