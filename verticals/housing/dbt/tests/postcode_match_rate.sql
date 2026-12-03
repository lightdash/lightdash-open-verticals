-- At least 99.5% of sales that have a postcode must resolve to an area.
-- ONS's own matching of this file missed 0.16%.
with rate as (
    select
        countif(has_geography) as matched,
        count(*) as with_postcode
    from {{ ref('int_sale_geography') }}
    where postcode_key is not null
)
select matched, with_postcode, safe_divide(matched, with_postcode) as match_rate
from rate
where safe_divide(matched, with_postcode) < 0.995
