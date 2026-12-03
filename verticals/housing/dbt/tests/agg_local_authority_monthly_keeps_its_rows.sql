-- The monthly roll-up has exactly one row for each local authority and month with a placed
-- sale, and no other rows: the rents and interest rates joined onto it must never add or
-- multiply rows.
with expected as (
    select local_authority_code, sale_month as month, count(*) as sales_count
    from {{ ref('fct_sales') }}
    where has_geography
    group by 1, 2
),

actual as (
    select local_authority_code, month, count(*) as row_count, sum(sales_count) as sales_count
    from {{ ref('agg_local_authority_monthly') }}
    group by 1, 2
)

select
    coalesce(expected.local_authority_code, actual.local_authority_code) as local_authority_code,
    coalesce(expected.month, actual.month) as month,
    expected.sales_count as expected_sales_count,
    actual.sales_count as actual_sales_count,
    actual.row_count
from expected
full outer join actual using (local_authority_code, month)
where actual.row_count is null
   or expected.sales_count is null
   or actual.row_count != 1
   or actual.sales_count != expected.sales_count
