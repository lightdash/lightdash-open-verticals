{{ config(severity='warn') }}
-- Energy consumption rows (staging already keeps only 2021 neighbourhoods, so this should be empty) whose neighbourhood code is not a 2021 neighbourhood, by code, plus
-- one no_code row. Warns so the count shows in the build output; the README lists the counts.
{{ unmapped_neighbourhood_codes(ref('stg_energy_consumption_lsoa')) }}
