{% macro energy_certificate_age_groups() %}
{#-
    The property age groups energy certificates are counted in. The register's construction age bands are the
    RdSAP bands (England and Wales: before 1900, 1900-1929, 1930-1949, 1950-1966, 1967-1975, 1976-1982,
    1983-1990, 1991-1995, 1996-2002, 2003-2006, 2007-2011, 2007 onwards, 2012 onwards, 2012-2021, 2022 onwards),
    the same bands without the "England and Wales: " prefix, Pre-1900 and Post-2006, and, on newer certificates,
    a single year. Each band falls wholly in one group: start is the first year of the group.
-#}
{{ return([
    {'key': 'before_1900', 'label': 'Before 1900', 'start': none},
    {'key': '1900_1929', 'label': '1900 to 1929', 'start': 1900},
    {'key': '1930_1949', 'label': '1930 to 1949', 'start': 1930},
    {'key': '1950_1975', 'label': '1950 to 1975', 'start': 1950},
    {'key': '1976_1990', 'label': '1976 to 1990', 'start': 1976},
    {'key': '1991_2006', 'label': '1991 to 2006', 'start': 1991},
    {'key': '2007_onwards', 'label': '2007 onwards', 'start': 2007},
]) }}
{% endmacro %}

{% macro energy_certificate_columns() %}
{#-
    The neighbourhood certificate columns after energy_certificates_count, in the order the models give them, each
    with its base: a summary is empty when its own base (the homes with a floor area, a rating or an age) is under 10.
    Bases are always given (0 where none). kind is int64 or float64.
-#}
{%- set columns = [
    {'name': 'energy_certificates_with_floor_area_count', 'kind': 'int64', 'base': none},
    {'name': 'median_floor_area_m2', 'kind': 'float64', 'base': 'energy_certificates_with_floor_area_count'},
    {'name': 'energy_certificates_rated_count', 'kind': 'int64', 'base': none},
] %}
{%- for rating in ['a', 'b', 'c', 'd', 'e', 'f', 'g'] %}
    {%- do columns.append({'name': 'energy_rating_' ~ rating ~ '_count', 'kind': 'int64', 'base': 'energy_certificates_rated_count'}) %}
    {%- do columns.append({'name': 'energy_rating_' ~ rating ~ '_share', 'kind': 'float64', 'base': 'energy_certificates_rated_count'}) %}
{%- endfor %}
{%- do columns.append({'name': 'energy_certificates_aged_count', 'kind': 'int64', 'base': none}) %}
{%- for group in energy_certificate_age_groups() %}
    {%- do columns.append({'name': 'property_age_' ~ group.key ~ '_count', 'kind': 'int64', 'base': 'energy_certificates_aged_count'}) %}
    {%- do columns.append({'name': 'property_age_' ~ group.key ~ '_share', 'kind': 'float64', 'base': 'energy_certificates_aged_count'}) %}
{%- endfor %}
{{ return(columns) }}
{% endmacro %}
