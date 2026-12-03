-- Links from an old local authority code to its successor, from the ONS Code
-- History Database. effective_date is when the new code came into use. Dates
-- before 2009 are not here: the pre-2009 four-character codes link to their
-- 2009 codes on 1 January 2009. The Code History Database file covers England and
-- Wales only, so the four Scottish council codes replaced since 2018 come from the
-- scottish_council_code_changes seed.
select
    nullif(old_code, '') as old_code,
    old_name,
    nullif(new_code, '') as new_code,
    new_name,
    safe.parse_date('%Y-%m-%d', nullif(effective_date, '')) as effective_date
from {{ source('raw', 'local_authority_changes') }}

union all

select
    old_code,
    old_name,
    new_code,
    new_name,
    safe.parse_date('%Y-%m-%d', effective_date) as effective_date
from {{ ref('scottish_council_code_changes') }}
