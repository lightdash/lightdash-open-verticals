-- DESNZ domestic electricity and gas use, one row per 2021 neighbourhood and year (2015 on), the two fuels
-- side by side. Each fuel's year is its own reporting year (electricity February to January, gas mid-May to
-- mid-May), so the two are not the same twelve months. Means and medians per meter are published figures:
-- never averaged or added. A blank at source stays empty. is_latest_year marks the newest year, which the
-- Lightdash explore shows by default, because meters are counted again every year.
with staged as (
    select * from {{ ref('stg_energy_consumption_lsoa') }}
)

select
    lsoa_code,
    year,
    {% for fuel in ['electricity', 'gas'] -%}
    max(if(fuel = '{{ fuel }}', meters, null)) as {{ fuel }}_meters,
    max(if(fuel = '{{ fuel }}', consumption_kwh, null)) as {{ fuel }}_consumption_kwh,
    max(if(fuel = '{{ fuel }}', mean_consumption_kwh_per_meter, null)) as {{ fuel }}_mean_kwh_per_meter,
    max(if(fuel = '{{ fuel }}', median_consumption_kwh_per_meter, null)) as {{ fuel }}_median_kwh_per_meter,
    {% endfor -%}
    any_value(period_start) as period_start,
    any_value(period_type) as period_type,
    any_value(period_label) as period_label,
    year = max(year) over () as is_latest_year
from staged
group by lsoa_code, year
