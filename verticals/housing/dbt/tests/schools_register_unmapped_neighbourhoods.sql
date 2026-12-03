{{ config(severity='warn') }}
-- Schools register rows (the register keeps placeholder codes such as 999999999 and a few Scottish data zones) whose neighbourhood code is not a 2021 neighbourhood, by code, plus
-- one no_code row. Warns so the count shows in the build output; the README lists the counts.
{{ unmapped_neighbourhood_codes(ref('stg_schools_register')) }}
