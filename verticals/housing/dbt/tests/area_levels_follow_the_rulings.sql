-- England, Wales, Scotland and Northern Ireland are always `country`, never `national`.
-- K02, K03 and K04 (the UK, Great Britain, England and Wales) are always `national`.
-- Code-less rows are checked by name: England, Wales, Scotland or Northern Ireland must be
-- `country` or `other`, never `national`. A national row overlaps the country rows beneath it, so the two are never summed together.
with areas as (
    select area_code, area_name, area_level from {{ ref('stg_ons_rents') }}
    union all select area_code, area_name, area_level from {{ ref('stg_ons_rent_quartiles') }}
    union all select area_code, area_name, area_level from {{ ref('stg_ons_affordability') }}
    union all select area_code, area_name, area_level from {{ ref('stg_ashe_earnings') }}
    union all select area_code, area_name, area_level from {{ ref('stg_hpi_repossessions') }}
    union all select area_code, area_name, area_level from {{ ref('stg_voa_council_tax_stock_band') }}
    union all select area_code, area_name, area_level from {{ ref('stg_council_tax_levels') }}
    union all select area_code, area_name, area_level from {{ ref('stg_net_additional_dwellings') }}
    union all select area_code, area_name, area_level from {{ ref('stg_net_additional_dwellings_components') }}
    union all select area_code, area_name, area_level from {{ ref('stg_house_building') }}
    union all select area_code, area_name, area_level from {{ ref('stg_vacant_dwellings') }}
    union all select area_code, area_name, area_level from {{ ref('stg_boe_rates') }}
)
select area_code, area_level, count(*) as row_count
from areas
where (area_code is null and area_name in ('England', 'Wales', 'Scotland', 'Northern Ireland')
       and area_level not in ('country', 'other'))
   or (area_code in ('E92000001', 'W92000004', 'S92000003', 'N92000002') and area_level != 'country')
   or (area_code in ('K02000001', 'K03000001', 'K04000001') and area_level != 'national')
group by 1, 2
