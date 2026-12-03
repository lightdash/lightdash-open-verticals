-- VOA council tax stock of properties by property type and band, every geography level in one table
-- (LSOA, MSOA, LAUA, CTYMET, REGL, NATL, ENGWAL, UNMD). A snapshot, so no period.
-- Total rows exist: use the all-properties column and band = All.
select
    geography,
    nullif(ecode, '') as area_code,
    nullif(ba_code, '') as billing_authority_code,
    area_name,
    -- NATL holds England and Wales as separate rows, so those take their level from the code
    {{ area_level('nullif(ecode, \'\')', "if(geography = 'NATL', null, geography)") }} as area_level,
    band,
    * except (geography, ba_code, ecode, area_name, band)
from {{ source('raw', 'voa_council_tax_stock_property_type') }}
