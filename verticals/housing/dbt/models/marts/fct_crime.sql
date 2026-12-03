{{ config(
    partition_by={'field': 'month', 'data_type': 'date', 'granularity': 'month'},
    cluster_by=['local_authority_code']
) }}

-- Street-level crime and anti-social behaviour by 2021 neighbourhood, month and crime type, every force's
-- crimes added together (the neighbourhood is where the anonymised map point falls, so a force's crimes can
-- land over the border, and British Transport Police points land everywhere). Each row takes the police
-- force area of its neighbourhood, and counts only when that force published a street file for the month
-- (is_force_published): a force area and month with no file is "not published", never zero, so crimes that
-- other forces placed there must not make it look covered. Every published row is kept, so totals match the
-- publisher: crimes with no location (no neighbourhood) and crimes in an area whose own force did not publish
-- carry is_force_published false.
with crimes as (
    select month, period_start, period_type, period_label, lsoa_code, crime_type, sum(crimes) as crimes
    from {{ ref('stg_police_crime') }}
    group by month, period_start, period_type, period_label, lsoa_code, crime_type
)

select
    crimes.lsoa_code,
    crimes.month,
    crimes.crime_type,
    crimes.crimes,
    neighbourhoods.local_authority_code,
    neighbourhoods.police_force_area_code,
    coalesce(coverage.is_published, false) as is_force_published,
    coalesce(coverage.is_possibly_partial, false) as is_possibly_partial,
    transport_police.is_transport_police_published,
    case
        when crimes.lsoa_code is null then 'no_code'
        when neighbourhoods.lsoa_code is null then 'unmapped'
        else 'current'
    end as mapping_status,
    crimes.period_start,
    crimes.period_type,
    crimes.period_label
from crimes
left join {{ ref('dim_neighbourhood') }} neighbourhoods using (lsoa_code)
left join {{ ref('int_police_force_coverage') }} coverage
    on coverage.police_force_area_code = neighbourhoods.police_force_area_code
    and coverage.month = crimes.month
left join (
    select distinct month, is_transport_police_published from {{ ref('int_police_force_coverage') }}
) transport_police on transport_police.month = crimes.month
