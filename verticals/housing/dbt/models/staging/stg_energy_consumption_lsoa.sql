-- DESNZ domestic electricity and gas consumption, one row per fuel, neighbourhood and year, on the 2021
-- neighbourhoods only: years from 2015 (earlier years are on the 2011 areas), without each year's
-- `Unallocated` row and without Scottish data zones. A year is the fuel's own reporting year, not a
-- calendar year: the domestic electricity year runs February to the next January (2024 is February 2024
-- to January 2025), and the gas year from mid-May to mid-May. period_start is 1 January of the labelled
-- year, a sort key only. A blank at source (no meters allocated) stays empty. The publisher says these
-- figures should not be added up to local authority, region or country.
select
    fuel,
    year,
    date(year, 1, 1) as period_start,
    'reporting_year' as period_type,
    cast(year as string) as period_label,
    la_code as local_authority_code,
    la as local_authority_name,
    msoa_code,
    msoa as msoa_name,
    lsoa_code,
    lsoa as lsoa_name,
    meters,
    consumption_kwh,
    mean_consumption_kwh_per_meter,
    median_consumption_kwh_per_meter
from {{ source('raw', 'energy_consumption_lsoa') }}
where year >= 2015
  and lsoa_code != 'Unallocated'
  and not starts_with(lsoa_code, 'S')
