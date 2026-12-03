-- Every residential property in the Environment Agency file is counted once by risk band, placed in a
-- neighbourhood or not (no UPRN, or a UPRN the ONS directory does not hold), so the bands add up to staging;
-- and the placed ones add up to the counts on dim_neighbourhood.
with staged as (
    select risk_band, count(*) as properties
    from {{ ref('stg_flood_risk_properties') }}
    where property_type = 'RES'
    group by 1
),

counted as (
    select risk_band, sum(properties) as properties, sum(if(placement_status = 'placed', properties, 0)) as placed
    from {{ ref('int_neighbourhood_flood') }}
    group by 1
),

dim as (
    select 'High' as risk_band, sum(properties_at_flood_risk_high) as properties from {{ ref('dim_neighbourhood') }}
    union all
    select 'Medium', sum(properties_at_flood_risk_medium) from {{ ref('dim_neighbourhood') }}
    union all
    select 'Low', sum(properties_at_flood_risk_low) from {{ ref('dim_neighbourhood') }}
    union all
    select 'Very low', sum(properties_at_flood_risk_very_low) from {{ ref('dim_neighbourhood') }}
)

select
    coalesce(staged.risk_band, counted.risk_band, dim.risk_band) as risk_band,
    staged.properties as staged,
    counted.properties as counted,
    counted.placed,
    dim.properties as on_dim
from staged
full join counted using (risk_band)
full join dim using (risk_band)
where staged.properties is distinct from counted.properties
   or counted.placed is distinct from dim.properties
