-- fct_house_building places the inferred Shropshire rows by reading Shropshire's row from the
-- lookup. It must be there exactly once and current, or those rows would lose their authority.
select count(*) as shropshire_rows
from {{ ref('int_local_authority_current') }}
where published_code = 'E06000051' and current_code = 'E06000051' and mapping_status = 'current'
having count(*) != 1
