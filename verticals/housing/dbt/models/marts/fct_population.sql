-- ONS mid-year population estimates, one row per published area and year, as published. Local authority,
-- county, region, country and national rows come from the area estimates (2011 to 2025); neighbourhood rows
-- from the 2021 neighbourhood estimates (2011 to 2024) and also carry lsoa_code. A population is a count on
-- one day, and the levels overlap, so nothing is summed: never across years or levels. A local authority row
-- is placed in today's authority through the code history; a neighbourhood row takes the current authority
-- it sits in from dim_neighbourhood, not the code in the ONS file (2021 boundaries to mid-2021, 2023
-- boundaries from mid-2022). is_latest_year marks the newest estimate of each area level, which the
-- Lightdash explore shows by default.
with placed as (
    {{ place_in_current_authority(ref('stg_population_local_authority')) }}
),

unioned as (
    select
        area_code_published,
        area_name,
        area_level,
        local_authority_code,
        mapping_status,
        cast(null as string) as lsoa_code,
        period_start,
        period_type,
        period_label,
        population
    from placed

    union all

    select
        staged.lsoa_code as area_code_published,
        staged.lsoa_name as area_name,
        'neighbourhood' as area_level,
        neighbourhoods.local_authority_code,
        if(neighbourhoods.lsoa_code is null, 'unmapped', 'current') as mapping_status,
        staged.lsoa_code,
        staged.period_start,
        staged.period_type,
        staged.period_label,
        staged.population
    from {{ ref('stg_population_lsoa') }} staged
    left join {{ ref('dim_neighbourhood') }} neighbourhoods using (lsoa_code)
)

select
    *,
    period_start = max(period_start) over (partition by area_level) as is_latest_year
from unioned
