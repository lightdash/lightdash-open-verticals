-- Valuation Office stock of properties by council tax band and build period, one row per area
-- (every geography level), band and build period, at the snapshot date. Counts are additive.
-- Totals are flagged is_total (band All or build period All): never add them to the rows they
-- total. Ranges to 2008, then single years. There is no 1940 to 1944 range. The publisher warns
-- that 2025 onwards may not compare with earlier editions (a new operating system), and
-- suppression is heavier here than in the other two tables. Rounded to 10 by the publisher.
-- The single-year columns (bp_ and a year) are read from the staged table, so the column a new
-- edition adds is carried without an edit.
{%- set ranges = {
    'bp_pre_1900': 'Before 1900', 'bp_1900_1918': '1900 to 1918', 'bp_1919_1929': '1919 to 1929',
    'bp_1930_1939': '1930 to 1939', 'bp_1945_1954': '1945 to 1954', 'bp_1955_1964': '1955 to 1964',
    'bp_1965_1972': '1965 to 1972', 'bp_1973_1982': '1973 to 1982', 'bp_1983_1992': '1983 to 1992',
    'bp_1993_1999': '1993 to 1999', 'bp_2000_2008': '2000 to 2008',
} -%}
{%- set cells = [] -%}
{%- for column, label in ranges.items() -%}
{%- do cells.append({'column': column, 'labels': {'build_period': label}}) -%}
{%- endfor -%}
{%- set staged = ref('stg_voa_council_tax_stock_build_period') -%}
{%- set years = [] -%}
{%- if execute -%}
{%- for column in adapter.get_columns_in_relation(staged) if modules.re.fullmatch('bp_[0-9]{4}', column.name | lower) -%}
{%- do years.append(column.name[3:] | int) -%}
{%- endfor -%}
{%- endif -%}
{%- for year in years | sort -%}
{%- do cells.append({'column': 'bp_' ~ year, 'labels': {'build_period': year | string}}) -%}
{%- endfor -%}
{%- do cells.append({'column': 'bp_unkw', 'labels': {'build_period': 'Unknown'}}) -%}
{%- do cells.append({'column': 'all_properties', 'labels': {'build_period': 'All'}}) %}
{{ council_tax_stock_fact(staged, 'voa_council_tax_stock_build_period', ['band'], ['build_period'], cells) }}
