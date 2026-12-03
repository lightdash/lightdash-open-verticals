-- Every Great Britain postcode with a grid reference, live or terminated, for placing points (such as
-- bus stops) by grid distance. Scottish postcodes are kept, so a point near the border can be seen to
-- be nearest a Scottish postcode rather than being pulled into England. lsoa_code is the 2021
-- neighbourhood in England and Wales and the 2022 data zone in Scotland. Latitude and longitude
-- place points published that way (such as Airbnb listings); is_live is false for a terminated
-- postcode.
select
    upper(replace(pcds, ' ', '')) as postcode_key,
    ctrycd as country_code,
    lsoacd as lsoa_code,
    ladcd as local_authority_code,
    if(safe_cast(lat as float64) between 49 and 61, safe_cast(lat as float64), null) as latitude,
    if(safe_cast(lat as float64) between 49 and 61, safe_cast(long as float64), null) as longitude,
    nullif(doterm, '') is null as is_live,
    safe_cast(east1m as int64) as easting,
    safe_cast(north1m as int64) as northing
from {{ source('raw', 'nspl') }}
where ctrycd in ('E92000001', 'W92000004', 'S92000003')
  and safe_cast(east1m as int64) is not null
  and safe_cast(north1m as int64) is not null
