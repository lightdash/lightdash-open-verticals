-- One row per supplier and quarter: the Citizens Advice star rating, contact ease rating, average call wait and
-- complaints per 10,000 customers. Joined to market share on supplier and quarter in the semantic layer.
with ratings as (
    select
        supplier,
        quarter_start,
        max(if(measure = 'star_rating', value, null)) as star_rating,
        max(if(measure = 'contact_ease_rating', value, null)) as contact_ease_rating,
        max(if(measure = 'call_wait_seconds', value, null)) as call_wait_seconds,
        max(if(measure = 'complaints_per_10000', value, null)) as complaints_per_10000
    from {{ ref('stg_citizens_advice_ratings') }}
    group by 1, 2
)

select
    concat(supplier, ' ', format_date('%Y-%m-%d', quarter_start)) as supplier_quarter_id,
    supplier,
    quarter_start,
    concat(cast(extract(year from quarter_start) as string), ' Q', cast(extract(quarter from quarter_start) as string)) as quarter,
    case
        when quarter_start < date '2020-07-01' then 'Before Q3 2020'
        when quarter_start < date '2025-10-01' then 'Q3 2020 to Q3 2025'
        else 'From Q4 2025'
    end as rating_method,
    quarter_start = max(quarter_start) over () as is_latest_quarter,
    star_rating,
    contact_ease_rating,
    call_wait_seconds,
    call_wait_seconds / 60 as call_wait_minutes,
    complaints_per_10000
from ratings
