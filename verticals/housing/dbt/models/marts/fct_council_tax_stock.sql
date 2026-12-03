-- Valuation Office stock of properties by council tax band, one row per area (every geography
-- level, down to neighbourhoods) and band, at the snapshot date. Counts are additive. band All
-- is the published total of all properties and is flagged is_total: never add it to the bands.
-- Band I exists in Wales only. Counts are rounded to 10 by the publisher, so bands add up to
-- the total only roughly.
{%- set cells = [] -%}
{%- for band in ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i'] -%}
{%- do cells.append({'column': 'band_' ~ band, 'labels': {'band': band | upper}}) -%}
{%- endfor -%}
{%- do cells.append({'column': 'all_properties', 'labels': {'band': 'All'}}) %}
with stock as (
    {{ council_tax_stock_fact(ref('stg_voa_council_tax_stock_band'), 'voa_council_tax_stock_band', [], ['band'], cells) }}
)

-- the key Lightdash uses to keep totals right when an authority is joined to its rows
select
    to_hex(md5(concat(geography, '|', coalesce(area_code_published, ''), '|', band))) as council_tax_stock_id,
    *
from stock
