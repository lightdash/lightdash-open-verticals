-- Welsh Index of Multiple Deprivation 2025, one row per Welsh 2021 neighbourhood: the overall rank and
-- the eight domain ranks, and the overall decile, quintile, quartile and deprivation group. Rank 1 and
-- decile 1 are the most deprived. Only the overall index has a decile. Relative within Wales only: never
-- put it in one column with the English index. Names are the Welsh Government's, so join on the code.
select
    lsoa_code,
    lsoa_name as lsoa_name_welsh_government,
    local_authority_name,
    overall_rank,
    income_rank,
    employment_rank,
    health_rank,
    education_rank,
    access_to_services_rank,
    housing_rank,
    community_safety_rank,
    physical_environment_rank,
    overall_decile,
    overall_quintile,
    overall_quartile,
    overall_deprivation_group
from {{ source('raw', 'welsh_deprivation') }}
