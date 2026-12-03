{#
  The census columns on dim_neighbourhood, one group per Census 2021 topic summary. Each group comes from one
  table only, because ONS perturbs counts and totals differ slightly between tables; a share is a part over its
  own group's total. `parts` maps a column to the staging measures it adds up (one measure for a published
  category). `exclusive` lists the parts that do not overlap, so they never add up to more than the total.
#}
{% macro census_groups() %}
{%- set ages_0_to_14 = ['ts007a_aged_4_years_and_under', 'ts007a_aged_5_to_9_years', 'ts007a_aged_10_to_14_years'] -%}
{%- set ages_15_to_64 = [] -%}
{%- for low in range(15, 65, 5) -%}
    {%- do ages_15_to_64.append('ts007a_aged_' ~ low ~ '_to_' ~ (low + 4) ~ '_years') -%}
{%- endfor -%}
{%- set ages_65_and_over = [
    'ts007a_aged_65_to_69_years', 'ts007a_aged_70_to_74_years', 'ts007a_aged_75_to_79_years',
    'ts007a_aged_80_to_84_years', 'ts007a_aged_85_years_and_over'
] -%}
{%- set occupations = {
    'workers_managers_directors': 'ts063_1_managers_directors_and_senior_officials',
    'workers_professional': 'ts063_2_professional_occupations',
    'workers_associate_professional': 'ts063_3_associate_professional_and_technical_occupations',
    'workers_administrative': 'ts063_4_administrative_and_secretarial_occupations',
    'workers_skilled_trades': 'ts063_5_skilled_trades_occupations',
    'workers_caring_leisure_service': 'ts063_6_caring_leisure_and_other_service_occupations',
    'workers_sales_customer_service': 'ts063_7_sales_and_customer_service_occupations',
    'workers_process_plant_machine': 'ts063_8_process_plant_and_machine_operatives',
    'workers_elementary': 'ts063_9_elementary_occupations',
} -%}
{%- set occupation_parts = {} -%}
{%- for column, measure in occupations.items() -%}
    {%- do occupation_parts.update({column: [measure]}) -%}
{%- endfor -%}
{%- do occupation_parts.update({'workers_occupation_groups_1_to_3': [
    occupations['workers_managers_directors'], occupations['workers_professional'],
    occupations['workers_associate_professional']
]}) -%}
{{ return([
    {
        'group': 'tenure', 'table_id': 'TS054',
        'total': 'households_tenure_total', 'total_measure': 'ts054_total_all_households',
        'parts': {
            'households_owned': ['ts054_owned'],
            'households_owned_outright': ['ts054_owned_owns_outright'],
            'households_owned_with_mortgage': ['ts054_owned_owns_with_a_mortgage_or_loan'],
            'households_shared_ownership': ['ts054_shared_ownership'],
            'households_social_rented': ['ts054_social_rented'],
            'households_private_rented': ['ts054_private_rented'],
            'households_rent_free': ['ts054_lives_rent_free'],
        },
        'exclusive': [
            'households_owned', 'households_shared_ownership', 'households_social_rented',
            'households_private_rented', 'households_rent_free'
        ],
    },
    {
        'group': 'household_composition', 'table_id': 'TS003',
        'total': 'households_composition_total', 'total_measure': 'ts003_total',
        'parts': {
            'households_one_person': ['ts003_one_person_household'],
            'households_one_person_aged_66_and_over': ['ts003_one_person_household_aged_66_years_and_over'],
            'households_single_family': ['ts003_single_family_household'],
            'households_lone_parent_family': ['ts003_single_family_household_lone_parent_family'],
            'households_other_types': ['ts003_other_household_types'],
        },
        'exclusive': ['households_one_person', 'households_single_family', 'households_other_types'],
    },
    {
        'group': 'age', 'table_id': 'TS007A',
        'total': 'residents_age_total', 'total_measure': 'ts007a_total',
        'parts': {
            'residents_aged_0_to_14': ages_0_to_14,
            'residents_aged_15_to_64': ages_15_to_64,
            'residents_aged_65_and_over': ages_65_and_over,
        },
        'exclusive': ['residents_aged_0_to_14', 'residents_aged_15_to_64', 'residents_aged_65_and_over'],
    },
    {
        'group': 'occupation', 'table_id': 'TS063',
        'total': 'workers_occupation_total',
        'total_measure': 'ts063_total_all_usual_residents_aged_16_years_and_over_in_employment_the_week_before_the_census',
        'parts': occupation_parts,
        'exclusive': occupations.keys() | list,
    },
    {
        'group': 'bedrooms', 'table_id': 'TS050',
        'total': 'households_bedrooms_total', 'total_measure': 'ts050_total_all_households',
        'parts': {
            'households_1_bedroom': ['ts050_1_bedroom'],
            'households_2_bedrooms': ['ts050_2_bedrooms'],
            'households_3_bedrooms': ['ts050_3_bedrooms'],
            'households_4_or_more_bedrooms': ['ts050_4_or_more_bedrooms'],
        },
        'exclusive': [
            'households_1_bedroom', 'households_2_bedrooms', 'households_3_bedrooms', 'households_4_or_more_bedrooms'
        ],
    },
]) }}
{% endmacro %}
