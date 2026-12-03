-- One row per company and tag it lists on YC's directory.
select distinct
    c.company_id,
    c.company_id || '/' || trim(tag) as company_tag_id,
    trim(tag) as tag
from {{ ref('stg_yc_companies') }} c,
    unnest(split(c.tags, ' | ')) as tag
where c.tags is not null and trim(tag) != ''
