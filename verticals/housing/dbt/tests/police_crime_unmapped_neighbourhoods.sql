{{ config(severity='warn') }}
-- Police crime rows (crimes with no location have no code and are counted in the no_code row) whose neighbourhood code is not a 2021 neighbourhood, by code, plus
-- one no_code row. Warns so the count shows in the build output; the README lists the counts.
{{ unmapped_neighbourhood_codes(ref('stg_police_crime')) }}
