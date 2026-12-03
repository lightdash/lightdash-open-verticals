-- One row per retail centre and census output area it overlaps, with the codes as CDRC published them, and the
-- share of the centre that lies in each. Many-to-many: an output area can touch
-- several centres and a centre spans several output areas, so weight by share_of_centre before adding anything up.
select
    concat(rc_id, '|', output_area_code) as centre_output_area_id,
    rc_id,
    output_area_code,
    case left(output_area_code, 1)
        when 'E' then 'England' when 'W' then 'Wales' when 'S' then 'Scotland' when 'N' then 'Northern Ireland'
    end as country,
    overlap_m2,
    share_of_centre
from {{ ref('stg_cdrc_output_area_lookup') }}
