-- One row per ten digit product code that counts as AI hardware, with a plain name and a category.
-- The name comes from the longest prefix in the product_groups seed that the code starts with.
with codes as (
    select
        product_code,
        max_by(product_description, month) as product_description,
        min(month) as first_month,
        max(month) as last_month
    from {{ ref('stg_census_imports') }}
    group by product_code
)

select
    codes.product_code,
    codes.product_description,
    product_groups.product,
    product_groups.category,
    product_groups.sort_order as product_order,
    codes.first_month,
    codes.last_month
from codes
inner join {{ ref('product_groups') }} product_groups
    on starts_with(codes.product_code, product_groups.code_prefix)
qualify row_number() over (partition by codes.product_code order by length(product_groups.code_prefix) desc) = 1
