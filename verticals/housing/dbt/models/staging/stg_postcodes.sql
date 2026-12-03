-- England and Wales postcodes only. Terminated postcodes are kept because a
-- sale stores the postcode as it stood on the day.
select
    upper(replace(pcds, ' ', '')) as postcode_key,
    pcds as postcode,
    regexp_extract(pcds, r'^(\S+) ') as postcode_district,
    oacd as output_area_code,
    lsoacd as lsoa_code,
    msoacd as msoa_code,
    ladcd as local_authority_code,
    nullif(rgncd, 'W99999999') as region_code,
    if(ctrycd = 'E92000001', 'England', 'Wales') as country,
    if(safe_cast(lat as float64) between 49 and 61, safe_cast(lat as float64), null) as latitude,
    if(safe_cast(lat as float64) between 49 and 61, safe_cast(long as float64), null) as longitude,
    pfacd as police_force_area_code,
    safe_cast(east1m as int64) as easting,
    safe_cast(north1m as int64) as northing,
    safe.parse_date('%Y%m', nullif(dointr, '')) as introduced_month,
    safe.parse_date('%Y%m', nullif(doterm, '')) as terminated_month
from {{ source('raw', 'nspl') }}
where ctrycd in ('E92000001', 'W92000004')
