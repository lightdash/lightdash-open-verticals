{{ config(tags=['freshness']) }}
-- The Valuation Office publishes each September a snapshot at 31 March, and this table gains a
-- column for that year (bp_2026 in the 2026 edition), so the newest year column is the snapshot.
-- Just before a release it is about 545 days old. Fails at 600 days.
{%- set staged = ref('stg_voa_council_tax_stock_build_period') -%}
{%- set years = [] -%}
{%- if execute -%}
{%- for column in adapter.get_columns_in_relation(staged) if modules.re.fullmatch('bp_[0-9]{4}', column.name | lower) -%}
{%- do years.append(column.name[3:] | int) -%}
{%- endfor -%}
{%- endif %}
select newest_snapshot
from (select {{ 'date(' ~ (years | max) ~ ', 3, 31)' if years else 'cast(null as date)' }} as newest_snapshot)
where newest_snapshot is null or date_diff(current_date(), newest_snapshot, day) > 600
