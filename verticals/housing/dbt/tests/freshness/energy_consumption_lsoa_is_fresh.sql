{{ config(tags=['freshness']) }}
-- DESNZ publishes the neighbourhood consumption series once a year, each December, adding the year
-- before last (2024 in December 2025). Measured from the end of the newest year (1 January after it),
-- the newest year is about 715 days old just before a release. Fails at 780 days, about two months late.
select max(year) as newest_year
from {{ ref('stg_energy_consumption_lsoa') }}
having max(year) is null or date_diff(current_date(), date(max(year) + 1, 1, 1), day) > 780
