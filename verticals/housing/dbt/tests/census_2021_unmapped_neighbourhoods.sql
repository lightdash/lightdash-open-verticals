{{ config(severity='warn') }}
-- Census 2021 neighbourhood rows whose neighbourhood code is not a 2021 neighbourhood, by code, plus
-- one no_code row. Warns so the count shows in the build output; the README lists the counts.
{{ unmapped_neighbourhood_codes(ref('stg_census_2021')) }}
