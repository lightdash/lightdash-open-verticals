{#-
    Column lists shared by a fact model and the test that checks it against staging. Each
    returns staged name -> fact name, or a list of names.
-#}

{% macro rent_columns() %}
{#- fct_rents: the published index, monthly and annual change and average rent, overall, by bedrooms and by property type. -#}
{%- set groups = {
    '': '',
    '_one_bed': '_one_bed',
    '_two_bed': '_two_bed',
    '_three_bed': '_three_bed',
    '_four_or_more_bed': '_four_or_more_bed',
    '_detached': '_detached',
    '_semidetached': '_semi_detached',
    '_terraced': '_terraced',
    '_flat_maisonette': '_flat_or_maisonette',
} -%}
{%- set out = {} -%}
{%- for staged, fact in groups.items() -%}
{%- do out.update({
    ('rent_index' if staged == '' else 'index' ~ staged): 'rent_index' ~ fact,
    'monthly_change' ~ staged: 'monthly_change' ~ fact ~ '_pct',
    'annual_change' ~ staged: 'annual_change' ~ fact ~ '_pct',
    'rental_price' ~ staged: 'average_rent' ~ fact ~ '_gbp',
}) -%}
{%- endfor -%}
{{ return(out) }}
{% endmacro %}


{% macro rent_quartile_columns() %}
{#- fct_rent_quartiles: the number of rents counted and the lower quartile, median and upper quartile rent, overall and by bedrooms. -#}
{%- set out = {
    'count_of_all_categories': 'rents_counted',
    'all_lower_quartile': 'lower_quartile_rent_gbp',
    'all_median': 'median_rent_gbp',
    'all_upper_quartile': 'upper_quartile_rent_gbp',
} -%}
{%- for staged, fact in {'studio': 'studio', 'one_bedrooms': 'one_bedroom', 'two_bedrooms': 'two_bedrooms', 'three_bedrooms': 'three_bedrooms', 'four_or_more_bedrooms': 'four_or_more_bedrooms'}.items() -%}
{%- do out.update({
    ('count_of_' ~ staged if staged == 'four_or_more_bedrooms' else 'count_of_rents_' ~ staged): 'rents_counted_' ~ fact,
    'lower_quartile_' ~ staged: 'lower_quartile_rent_' ~ fact ~ '_gbp',
    'median_' ~ staged: 'median_rent_' ~ fact ~ '_gbp',
    'upper_quartile_' ~ staged: 'upper_quartile_rent_' ~ fact ~ '_gbp',
}) -%}
{%- endfor -%}
{{ return(out) }}
{% endmacro %}


{% macro planning_application_columns() %}
{#- fct_planning_applications: every count column of stg_planning_decisions, a few renamed to plainer names. Read from the warehouse, so a new published column is carried without editing. -#}
{%- set renames = {
    'determination_applications_received_applications_received': 'determination_applications_received',
    'regulation_3': 'regulation_3_applications',
    'regulation_4': 'regulation_4_applications',
    'applications_accompanied_by_a_planning_performance_agreement_ppa': 'applications_with_a_planning_performance_agreement',
} -%}
{%- set not_counts = ['period_start', 'period_type', 'period_label', 'financial_year_label', 'area_code', 'area_name', 'area_level', 'region_name'] -%}
{%- set staged = ref('stg_planning_decisions') -%}
{%- set out = {} -%}
{%- if execute -%}
{%- for column in adapter.get_columns_in_relation(staged) if column.name not in not_counts -%}
{%- do out.update({column.name: renames.get(column.name, column.name)}) -%}
{%- endfor -%}
{%- endif -%}
{{ return(out) }}
{% endmacro %}


{% macro housing_supply_flows() %}
{#- The main flows of table 123 that make net additional dwellings: new build + conversions + change of use + other gains and losses - demolitions (+ the Census 2021 adjustment to 2020-21). -#}
{{ return(['new_build_completions', 'net_conversions', 'net_change_of_use', 'net_other_gains_and_losses', 'demolitions', 'adjustment_to_census_2021']) }}
{% endmacro %}


{% macro housing_supply_permitted_development() %}
{#- The "of which" permitted development splits of table 123: parts of the main flows, never added to them. -#}
{{ return([
    'pdr_total_to_residential', 'pdr_office_to_residential', 'pdr_agricultural_to_residential',
    'pdr_storage_to_residential', 'pdr_light_industrial_to_residential',
    'pdr_commercial_business_service_to_residential', 'pdr_any_other_to_residential', 'pdr_unspecified_to_residential',
    'new_build_pdr_total', 'new_build_pdr_demolition_and_construction', 'new_build_pdr_unspecified',
    'new_build_pdr_upwards_detached_commercial', 'new_build_pdr_upwards_detached_flats',
    'new_build_pdr_upwards_detached_houses', 'new_build_pdr_upwards_terraced_commercial',
    'new_build_pdr_upwards_terraced_houses', 'demolitions_pdr',
]) }}
{% endmacro %}


{% macro development_type_label(column) %}
{#- fct_planning_by_development_type: the publisher's development type codes in words. A code with no label gives null, which the not_null test on development_type_label fails on. -#}
{%- set labels = {
    'grand_total': 'All types (published total)',
    'major_total': 'Major: all types (published total)',
    'minor_total': 'Minor: all types (published total)',
    'other_total': 'Other: all types (published total)',
    'major_dwellings': 'Major: dwellings (10 or more homes)',
    'major_offices_rd_light_industry': 'Major: offices, research and light industry',
    'major_general_industry_storage_warehousing': 'Major: general industry, storage and warehousing',
    'major_retail_and_services': 'Major: retail and services',
    'major_traveller_caravan_pitches': 'Major: traveller caravan pitches',
    'major_all_other_developments': 'Major: all other developments',
    'major_technical_details_consent': 'Major: technical details consent',
    'public_service_infrastructure_developments': 'Major: public service infrastructure',
    'minor_dwellings': 'Minor: dwellings (1 to 9 homes)',
    'minor_offices_rd_light_industry': 'Minor: offices, research and light industry',
    'minor_general_industry_storage_warehousing': 'Minor: general industry, storage and warehousing',
    'minor_retail_and_services': 'Minor: retail and services',
    'minor_traveller_caravan_pitches': 'Minor: traveller caravan pitches',
    'minor_all_other_developments': 'Minor: all other developments',
    'minor_technical_details_consent': 'Minor: technical details consent',
    'minor_permission_in_principle': 'Minor: permission in principle',
    'householder_developments': 'Householder developments',
    'change_of_use': 'Change of use',
    'advertisements': 'Advertisements',
    'listed_building_consents_to_alter_or_extend': 'Listed building consents to alter or extend',
    'listed_building_consents_to_demolish': 'Listed building consents to demolish',
    'relevant_demolition_in_a_conservation_area': 'Relevant demolition in a conservation area',
    'certificates_of_lawful_development': 'Certificates of lawful development',
    'notifications': 'Notifications',
    'all_others': 'All other applications',
} -%}
case {{ column }}
    {%- for code, label in labels.items() %}
    when '{{ code }}' then '{{ label }}'
    {%- endfor %}
end
{%- endmacro %}
