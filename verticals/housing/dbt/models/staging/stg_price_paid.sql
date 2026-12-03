-- The only model that reads the publisher's sale file. Codes are decoded to
-- plain words and the postcode gets a join key with spaces removed.
select
    trim(transaction_id, '{}') as sale_id,
    price as price_gbp,
    date(parse_timestamp('%Y-%m-%d %H:%M', date_of_transfer)) as sale_date,
    nullif(trim(postcode), '') as postcode,
    nullif(upper(replace(postcode, ' ', '')), '') as postcode_key,
    case property_type
        when 'D' then 'Detached'
        when 'S' then 'Semi-detached'
        when 'T' then 'Terraced'
        when 'F' then 'Flat'
        else 'Other'
    end as property_type,
    old_new = 'Y' as is_new_build,
    case duration
        when 'F' then 'Freehold'
        when 'L' then 'Leasehold'
        else 'Unknown'
    end as tenure,
    nullif(trim(paon), '') as house_number_or_name,
    nullif(trim(saon), '') as flat,
    nullif(trim(street), '') as street,
    nullif(trim(locality), '') as locality,
    nullif(trim(town_city), '') as town,
    nullif(trim(district), '') as district,
    nullif(trim(county), '') as county,
    if(ppd_category_type = 'B', 'Additional', 'Standard') as sale_category
from {{ source('raw', 'price_paid') }}
