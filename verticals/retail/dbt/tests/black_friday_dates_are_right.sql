-- Black Friday is the day after the fourth Thursday of November.
select distinct season, black_friday
from {{ ref('fct_christmas_spending') }}
where (season, black_friday) not in (
    (2020, date '2020-11-27'), (2021, date '2021-11-26'), (2022, date '2022-11-25'), (2023, date '2023-11-24'),
    (2024, date '2024-11-29'), (2025, date '2025-11-28'), (2026, date '2026-11-27'))
