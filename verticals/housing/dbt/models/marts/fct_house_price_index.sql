-- Official UK House Price Index by area and month. Council rows in all four nations carry the
-- council's code in local_authority_code (the index publishes councils under their current
-- codes; the Isles of Scilly are not published), so they join the local authority hub.
select
    index.*,
    case
        when regexp_contains(index.area_code, r'^(E06|E07|E08|E09|W06|S12|N09)') then 'Local authority'
        when regexp_contains(index.area_code, r'^(E10|E11|E13)') then 'County or combined area'
        when starts_with(index.area_code, 'E12') then 'Region'
        when regexp_contains(index.area_code, r'^(E92|W92|S92|N92)') then 'Country'
        when starts_with(index.area_code, 'K') then 'United Kingdom or Great Britain'
        else 'Other'
    end as area_type,
    regexp_contains(index.area_code, r'^(E06|E07|E08|E09|W06)') as is_england_wales_local_authority,
    authorities.local_authority_code,
    index.month = max(index.month) over () as is_latest_month
from {{ ref('stg_house_price_index') }} index
left join {{ ref('dim_local_authority') }} authorities on authorities.local_authority_code = index.area_code
