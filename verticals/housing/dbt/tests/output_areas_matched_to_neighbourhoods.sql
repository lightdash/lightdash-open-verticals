-- At least 99.9% of the premises in Ofcom's English and Welsh output areas sit in an output area the postcode
-- lookup places in a 2021 neighbourhood. When the share falls below that, every output area not matched is listed.
with areas as (
    select ofcom.output_area_code, ofcom.all_premises, area_lookup.lsoa_code
    from {{ ref('stg_ofcom_broadband_coverage') }} ofcom
    left join {{ ref('int_output_area_neighbourhood') }} area_lookup using (output_area_code)
    where substr(ofcom.output_area_code, 1, 3) in ('E00', 'W00')
),

matched as (
    select safe_divide(sum(if(lsoa_code is not null, all_premises, 0)), sum(all_premises)) as matched_share
    from areas
)

select areas.output_area_code, areas.all_premises, matched.matched_share
from areas
cross join matched
where matched.matched_share is null
   or (matched.matched_share < 0.999 and areas.lsoa_code is null)
