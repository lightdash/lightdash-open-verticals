{{ config(
    partition_by={'field': 'sale_date', 'data_type': 'date', 'granularity': 'month'},
    cluster_by=['local_authority_code', 'property_type']
) }}

-- One row per home sale. Address columns are for display and filtering only.
with sales as (
    select
        s.*,
        g.postcode_district,
        g.output_area_code,
        g.lsoa_code,
        g.msoa_code,
        g.local_authority_code,
        g.region_code,
        g.country,
        g.latitude,
        g.longitude,
        g.postcode_district_latitude,
        g.postcode_district_longitude,
        g.has_geography,
        date_trunc(s.sale_date, month) as sale_month,
        -- the same home across its sales: postcode, house number or name, flat
        if(
            s.postcode_key is not null and s.house_number_or_name is not null,
            to_hex(md5(concat(s.postcode_key, '|', s.house_number_or_name, '|', coalesce(s.flat, '')))),
            null
        ) as property_key
    from {{ ref('stg_price_paid') }} s
    join {{ ref('int_sale_geography') }} g using (sale_id)
),

latest as (
    select max(sale_month) as latest_month from sales
)

select
    sales.* except (postcode_key),
    sales.postcode_key,
    if(property_key is null, null,
       row_number() over (partition by property_key order by sale_date, sale_id)) as sale_sequence,
    if(property_key is null, null,
       lag(price_gbp) over (partition by property_key order by sale_date, sale_id)) as previous_price_gbp,
    if(property_key is null, null,
       lag(sale_date) over (partition by property_key order by sale_date, sale_id)) as previous_sale_date,
    if(property_key is null, null,
       safe_divide(price_gbp - lag(price_gbp) over (partition by property_key order by sale_date, sale_id),
                   lag(price_gbp) over (partition by property_key order by sale_date, sale_id))) as price_change_since_previous_sale,
    if(property_key is null, null,
       date_diff(sale_date, lag(sale_date) over (partition by property_key order by sale_date, sale_id), day) / 365.25) as years_since_previous_sale,
    -- sales register late, so the two newest months are still filling in
    sale_month >= date_sub(latest.latest_month, interval 1 month) as is_provisional,
    -- counts keep rising for about a year as late registrations arrive; the
    -- official index revises the same twelve months
    sale_month >= date_sub(latest.latest_month, interval 11 month) as is_subject_to_revision
from sales
cross join latest
