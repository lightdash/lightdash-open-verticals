-- A neighbourhood's broadband share is its output areas' summed premises count over their summed All Premises
-- (the denominator every Ofcom share uses), never an average of shares; for a neighbourhood with one output
-- area in Ofcom's file it is Ofcom's own published percentage, to one decimal place.
{%- set measures = {
    'premises_gigabit': ['number_of_premises_with_gigabit_availability', 'gigabit_availability_premises'],
    'premises_superfast': ['number_of_premises_with_sfbb_availability', 'sfbb_availability_premises'],
    'premises_ultrafast_300': ['number_of_premises_with_ufbb_availability', 'ufbb_availability_premises'],
    'premises_without_decent_broadband': [
        'number_of_premises_unable_to_receive_decent_broadband_from_fixed_or_fwa',
        'of_premises_unable_to_receive_decent_broadband_from_fixed_or_fwa'
    ],
} %}
with areas as (
    select
        area_lookup.lsoa_code,
        count(*) as output_areas,
        sum(ofcom.all_premises) as premises,
        {%- for column, published in measures.items() %}
        sum(ofcom.{{ published[0] }}) as {{ column }},
        any_value(ofcom.{{ published[1] }}) as {{ column }}_published_pct,
        {%- endfor %}
    from {{ ref('stg_ofcom_broadband_coverage') }} ofcom
    join {{ ref('int_output_area_neighbourhood') }} area_lookup using (output_area_code)
    group by 1
)

select dim.lsoa_code, '{{ measures.keys() | join("|") }}' as measures, areas.output_areas
from {{ ref('dim_neighbourhood') }} dim
left join areas using (lsoa_code)
where (areas.lsoa_code is null) != (dim.premises is null)
   or dim.premises != areas.premises
{%- for column in measures %}
   or dim.{{ column }} != areas.{{ column }}
   or abs(dim.{{ column }}_share - safe_divide(areas.{{ column }}, areas.premises)) > 1e-12
   or (areas.output_areas = 1 and abs(dim.{{ column }}_share * 100 - areas.{{ column }}_published_pct) > 0.05 + 1e-9)
{%- endfor %}
