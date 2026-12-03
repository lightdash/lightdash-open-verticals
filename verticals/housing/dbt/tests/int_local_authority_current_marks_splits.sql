-- Powys, East Hertfordshire, Gateshead and Barnsley each split into two new codes, so they
-- cannot be rolled forward by code. They, and every older code that leads into one of them
-- (the pre-2009 four-character codes), must be exactly `split`.
with splitting as (
    select old_code as code
    from {{ ref('stg_local_authority_changes') }}
    group by 1
    having count(distinct new_code) > 1
),

expected as (
    select code as published_code from splitting
    union distinct
    select changes.old_code
    from {{ ref('stg_local_authority_changes') }} changes
    join splitting on splitting.code = changes.new_code
    union distinct
    select code from unnest(['W06000007', 'E08000020', 'E07000097', 'E08000016']) as code
)

select expected.published_code, mapping.mapping_status
from expected
left join {{ ref('int_local_authority_current') }} mapping using (published_code)
where mapping.mapping_status is distinct from 'split'
