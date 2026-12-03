-- Before 2012 the earnings file gives councils a three-digit code, which the loader's own
-- minimum-authorities check counts as a council. They are staged as local_authority (and
-- then show in the warn test as unmapped). Two-digit codes are counties and stay other.
select area_code, area_level, count(*) as row_count
from {{ ref('stg_ashe_earnings') }}
where (regexp_contains(area_code, r'^\d{3}$') and area_level != 'local_authority')
   or (regexp_contains(area_code, r'^\d{1,2}$') and area_level != 'other')
group by 1, 2
