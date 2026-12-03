-- One row per launched YC company. Lists stay as " | " joined text; stg_yc_company_names and fct_company_tags split them.
select
    id as company_id,
    name as company,
    slug,
    nullif(former_names, '') as former_names,
    nullif(website, '') as website,
    nullif(all_locations, '') as all_locations,
    nullif(one_liner, '') as one_liner,
    nullif(long_description, '') as long_description,
    team_size,
    nullif(nullif(industry, ''), 'Unspecified') as industry,
    nullif(nullif(subindustry, ''), 'Unspecified') as subindustry,
    nullif(tags, '') as tags,
    nullif(regions, '') as regions,
    launched_at,
    top_company,
    is_hiring,
    nonprofit,
    nullif(batch, 'Unspecified') as batch,
    status,
    nullif(stage, '') as stage,
    url as yc_url
from {{ source('raw', 'yc_companies') }}
