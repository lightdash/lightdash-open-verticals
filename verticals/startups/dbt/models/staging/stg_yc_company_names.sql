-- One row per company and name it has gone by. former_names is null when there are none, so it is defaulted to an
-- empty string before splitting: a null array would drop the company from the unnest.
select distinct
    company_id,
    name,
    {{ normalise_name('name') }} as name_key
from {{ ref('stg_yc_companies') }},
    unnest(array_concat([company, slug], split(ifnull(former_names, ''), ' | '))) as name
where trim(name) != ''
