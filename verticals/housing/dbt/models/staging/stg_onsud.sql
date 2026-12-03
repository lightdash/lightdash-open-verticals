-- ONS UPRN Directory, one row per address point (UPRN) in England and Wales, with its grid reference,
-- postcode and 2021 census areas. It holds current and previous UPRNs, residential and not, so it is a
-- lookup, not a count of homes. About 38 million rows: select only the columns you need.
select
    uprn,
    gridgb1e as easting,
    gridgb1n as northing,
    pcds as postcode,
    upper(replace(pcds, ' ', '')) as postcode_key,
    oacd as output_area_code,
    lsoacd as lsoa_code,
    msoacd as msoa_code,
    ladcd as local_authority_code
from {{ source('raw', 'onsud') }}
