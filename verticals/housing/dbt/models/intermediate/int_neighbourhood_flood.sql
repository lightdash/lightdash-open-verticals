{{ config(materialized='table') }}
-- A table: it joins the ONS UPRN Directory (about 38 million rows, unclustered), so it reads only two of its
-- columns, once.
--
-- Residential properties (property type RES) in the Environment Agency's Risk of Flooding from Rivers and Sea
-- file, England only, counted by the 2021 neighbourhood the UPRN Directory puts each UPRN in, and by risk band.
-- Properties that cannot be placed stay in, with an empty lsoa_code and the reason in placement_status, so the
-- bands add up to the publisher's file.
with homes as (
    select uprn, risk_band
    from {{ ref('stg_flood_risk_properties') }}
    where property_type = 'RES'
),

directory as (
    select uprn, lsoa_code
    from {{ ref('stg_onsud') }}
    where uprn in (select uprn from homes where uprn is not null)
)

select
    directory.lsoa_code,
    homes.risk_band,
    case
        when homes.uprn is null then 'no_uprn'
        when directory.uprn is null then 'not_in_directory'
        else 'placed'
    end as placement_status,
    count(*) as properties
from homes
left join directory using (uprn)
group by 1, 2, 3
