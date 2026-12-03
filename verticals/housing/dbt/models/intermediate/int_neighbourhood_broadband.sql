-- One row per 2021 neighbourhood with Ofcom's fixed broadband premises counts (Connected Nations, all premises)
-- summed over its output areas. Every Ofcom share is its count over All Premises, so a neighbourhood's share is
-- the summed count over summed All Premises (worked out in dim_neighbourhood), never an average of percentages.
-- Output areas reach neighbourhoods through the postcode lookup; Scottish and Northern Irish areas drop out.
select
    area_lookup.lsoa_code,
    count(*) as output_areas,
    sum(ofcom.all_premises) as premises,
    sum(ofcom.number_of_premises_with_gigabit_availability) as premises_gigabit,
    sum(ofcom.number_of_premises_with_sfbb_availability) as premises_superfast,
    sum(ofcom.number_of_premises_with_ufbb_availability) as premises_ultrafast_300,
    sum(ofcom.number_of_premises_unable_to_receive_decent_broadband_from_fixed_or_fwa) as premises_without_decent_broadband
from {{ ref('stg_ofcom_broadband_coverage') }} ofcom
join {{ ref('int_output_area_neighbourhood') }} area_lookup using (output_area_code)
group by 1
