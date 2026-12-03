-- Sales with no postcode must stay in the data, flagged as having no geography.
-- Fails if there are none (they were dropped) or if any claims a geography.
with missing as (
    select count(*) as sales, countif(has_geography) as wrongly_placed
    from {{ ref('int_sale_geography') }}
    where postcode_key is null
)
select * from missing where sales = 0 or wrongly_placed > 0
