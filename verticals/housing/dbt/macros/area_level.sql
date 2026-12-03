{% macro area_level(code, published_level=none) %}
{#-
    The one place an area is given a level, in one vocabulary for every source:
    local_authority, county, region, country, national, neighbourhood,
    wider_neighbourhood, other. The list is the area_levels var in dbt_project.yml.

    country is England, Wales, Scotland or Northern Ireland, each on its own (E92,
    W92, S92, N92 and the publishers' own "england" label). national is only a union of
    countries: K02 (UK), K03 (Great Britain), K04 (England and Wales) and the Valuation
    Office's ENGWAL. A national row overlaps the country rows beneath it, so the two
    levels are never summed together.

    A level the publisher already gives wins where we can translate it. Otherwise the
    level comes from the prefix of a 9-character ONS code. Codes that are not ONS codes
    (the old ministry codes such as E3905, the pre-2009 codes such as 40UE) are never
    guessed from their shape: they stay "other" unless the publisher or the loader gave a
    level. Scottish council areas (S12) and Northern Irish councils (N09) are
    local_authority: the current-authority lookup covers all four nations (Scotland's
    four replaced codes link through the scottish_council_code_changes seed).
-#}
{%- if published_level is none -%}
{%- set published = 'null' -%}
{%- else -%}
{%- set published = "case lower(" ~ published_level ~ ")
        when 'local_authority' then 'local_authority'
        when 'laua' then 'local_authority'
        when 'county' then 'county'
        when 'ctymet' then 'county'
        when 'regl' then 'region'
        when 'england' then 'country'
        when 'engwal' then 'national'
        when 'lsoa' then 'neighbourhood'
        when 'msoa' then 'wider_neighbourhood'
        when 'other' then 'other'
        when 'development_corporation' then 'other'
        when 'national_park' then 'other'
        when 'police' then 'other'
        when 'fire' then 'other'
        when 'combined_authority' then 'other'
        when 'greater_london_authority' then 'other'
        when 'aggregate' then 'other'
        when 'unmd' then 'other'
    end" -%}
{%- endif -%}
coalesce(
    {{ published }},
    case
        when length({{ code }}) != 9 then 'other'
        when upper(left({{ code }}, 3)) in ('E06', 'E07', 'E08', 'E09', 'W06', 'S12', 'N09') then 'local_authority'
        when upper(left({{ code }}, 3)) in ('E10', 'E11', 'E13') then 'county'
        when upper(left({{ code }}, 3)) = 'E12' then 'region'
        when upper(left({{ code }}, 3)) in ('K02', 'K03', 'K04') then 'national'
        when upper(left({{ code }}, 3)) in ('E92', 'W92', 'S92', 'N92') then 'country'
        when upper(left({{ code }}, 3)) in ('E01', 'W01') then 'neighbourhood'
        when upper(left({{ code }}, 3)) in ('E02', 'W02') then 'wider_neighbourhood'
        else 'other'
    end
)
{%- endmacro %}
