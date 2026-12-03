-- Valuation Office stock of properties by council tax band, property type and number of
-- bedrooms, one row per area (every geography level), band, property type and bedrooms, at the
-- snapshot date. Counts are additive. Totals are flagged is_total (band All, property type All
-- or bedrooms All): never add them to the rows they total. Annexes, caravans and properties of
-- unknown type have no bedroom split (bedrooms Not applicable). Rounded to 10 by the publisher.
{%- set types = {'bungalow': 'Bungalow', 'flat_mais': 'Flat or maisonette', 'house_terraced': 'Terraced house', 'house_semi': 'Semi-detached house', 'house_detached': 'Detached house'} -%}
{%- set bedrooms = {'1': '1', '2': '2', '3': '3', '4': '4', '5': '5', '6': '6 or more', 'unkw': 'Unknown', 'total': 'All'} -%}
{%- set cells = [] -%}
{%- for type_column, type_label in types.items() -%}
{%- for bedroom_column, bedroom_label in bedrooms.items() -%}
{%- do cells.append({'column': type_column ~ '_' ~ bedroom_column, 'labels': {'property_type': type_label, 'bedrooms': bedroom_label}}) -%}
{%- endfor -%}
{%- endfor -%}
{%- for column, label in {'annexe': 'Annexe', 'caravan_houseboat_mobilehome': 'Caravan, houseboat or mobile home', 'unknown': 'Unknown'}.items() -%}
{%- do cells.append({'column': column, 'labels': {'property_type': label, 'bedrooms': 'Not applicable'}}) -%}
{%- endfor -%}
{%- do cells.append({'column': 'all_properties', 'labels': {'property_type': 'All', 'bedrooms': 'All'}}) %}
{{ council_tax_stock_fact(ref('stg_voa_council_tax_stock_property_type'), 'voa_council_tax_stock_property_type', ['band'], ['property_type', 'bedrooms'], cells) }}
