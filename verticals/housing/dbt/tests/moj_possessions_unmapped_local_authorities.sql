{{ config(severity='warn') }}
-- Local-authority-level codes in stg_moj_possessions that are unmapped or split in
-- int_local_authority_current. Warns so the count shows in the build output;
-- fact models decide what to do with these rows.
{{ unmapped_local_authority_codes(ref('stg_moj_possessions')) }}

union all

-- Court records the publisher could not place: code 1000 ("Not Identified"), and six rows
-- with no code. Both are level other, so the macro above does not see them.
select
    if(area_code = '1000', 'not_identified', 'no_code_other') as problem,
    area_code,
    any_value(area_name) as area_name,
    count(*) as row_count
from {{ ref('stg_moj_possessions') }}
where area_level = 'other' and (area_code = '1000' or area_code is null)
group by 1, 2
