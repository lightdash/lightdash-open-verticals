-- Where rental yield is given it lies between 1% and 12%, in the monthly roll-up and the local
-- authority by year hub, and each has yields at all. Outside that range a rent or a median price is wrong (a unit slip, a rent
-- placed in the wrong authority), not cheap or dear housing.
--
-- Measured on 26 November 2026, on the standard-sales median: monthly 1.43% (Kensington and
-- Chelsea, July 2021, 50 standard sales at a median of 2,195,000) to 8.85% (Newcastle-under-Lyme,
-- January 2017, 241 standard sales at a median of 75,000), half of all authority-months between
-- 3.5% and 4.4%; annual 2.32% (Kensington and Chelsea, 2018) to 7.07% (Newcastle upon Tyne,
-- 2026, ten months of rent). The bounds leave 0.4 points below the lowest and
-- three points above the highest.
with yields as (
    select 'monthly' as roll_up, local_authority_code, format_date('%Y-%m', month) as period, rental_yield
    from {{ ref('agg_local_authority_monthly') }}

    union all

    select 'annual', local_authority_code, cast(year as string), rental_yield
    from {{ ref('dim_local_authority_year') }}
)

select roll_up, local_authority_code, period, rental_yield
from yields
where rental_yield < 0.01 or rental_yield > 0.12

union all

select roll_up, 'no yields', null, null
from (select 'monthly' as roll_up union all select 'annual')
where roll_up not in (select roll_up from yields where rental_yield is not null)
