-- Each nation's decile summary has ten rows whose neighbourhood counts add up to every neighbourhood of that
-- nation with both a decile and a median price, so no neighbourhood is dropped or counted twice.
with expected as (
    select
        countif(neighbourhoods.english_deprivation_decile is not null) as english,
        countif(neighbourhoods.welsh_deprivation_decile is not null) as welsh
    from {{ ref('dim_neighbourhood') }} neighbourhoods
    join {{ ref('agg_neighbourhood') }} figures using (lsoa_code)
    where figures.median_price_last_36_months_gbp is not null
),

english as (
    select count(*) as deciles, sum(neighbourhoods_with_price) as neighbourhoods
    from {{ ref('agg_english_deprivation_decile_prices') }}
),

welsh as (
    select count(*) as deciles, sum(neighbourhoods_with_price) as neighbourhoods
    from {{ ref('agg_welsh_deprivation_decile_prices') }}
)

select 'England' as nation, english.deciles, english.neighbourhoods, expected.english as expected
from english cross join expected
where english.deciles != 10 or english.neighbourhoods != expected.english
union all
select 'Wales', welsh.deciles, welsh.neighbourhoods, expected.welsh
from welsh cross join expected
where welsh.deciles != 10 or welsh.neighbourhoods != expected.welsh
