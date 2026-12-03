{{ config(severity='warn') }}
-- A local authority code newer than the bundled names file shows as its raw
-- code on dashboards. Warns so someone can update the names source.
select local_authority_code
from {{ ref('stg_local_authorities') }}
where not has_published_name
