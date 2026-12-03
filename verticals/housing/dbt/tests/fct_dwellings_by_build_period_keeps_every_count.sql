-- Nothing lost or counted twice: by area level and band, the fact's dwellings (every cell,
-- totals included) add up to the sum of every count column in staging.
{%- set counts = [] -%}
{%- if execute -%}
{%- for column in adapter.get_columns_in_relation(ref('stg_voa_council_tax_stock_build_period')) if column.dtype == 'INT64' -%}
{%- do counts.append('coalesce(' ~ column.name ~ ', 0)') -%}
{%- endfor -%}
{%- endif -%}
{{ totals_that_differ(
    'select area_level, band, dwellings from ' ~ ref('fct_dwellings_by_build_period'),
    'select area_level, band, ' ~ (counts | join(' + ')) ~ ' as dwellings from ' ~ ref('stg_voa_council_tax_stock_build_period'),
    ['area_level', 'band'],
    ['dwellings']
) }}
