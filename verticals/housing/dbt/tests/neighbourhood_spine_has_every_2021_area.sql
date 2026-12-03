-- The spine holds exactly the 2021 neighbourhoods: 33,755 in England (E01) and 1,917 in Wales
-- (W01), each once, and nothing else. Returns a row for each country whose count is wrong.
with counts as (
    select
        countif(starts_with(lsoa_code, 'E01')) as english,
        countif(starts_with(lsoa_code, 'W01')) as welsh,
        countif(not (starts_with(lsoa_code, 'E01') or starts_with(lsoa_code, 'W01'))) as other,
        count(*) - count(distinct lsoa_code) as repeated
    from {{ ref('int_neighbourhood_spine') }}
)

select * from counts
where english != 33755 or welsh != 1917 or other != 0 or repeated != 0
