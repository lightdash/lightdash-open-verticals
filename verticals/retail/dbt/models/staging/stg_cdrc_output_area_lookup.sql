-- Which census output areas each CDRC retail centre overlaps, and the share of the centre in each.
select rc_id, output_area_code, overlap_m2, share_of_centre
from {{ source('raw', 'cdrc_output_area_lookup') }}
