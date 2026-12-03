-- Exactly two months must be marked as still filling in and exactly twelve as
-- having counts that are still rising, and they must be the newest ones.
with months as (
    select
        sale_month,
        logical_or(is_provisional) as is_provisional,
        logical_or(is_subject_to_revision) as is_subject_to_revision,
        dense_rank() over (order by sale_month desc) as recency
    from {{ ref('fct_sales') }}
    group by 1
)
select *
from months
where is_provisional != (recency <= 2)
   or is_subject_to_revision != (recency <= 12)
