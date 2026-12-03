-- fct_planning_applications sums every column of stg_planning_decisions that is not an identifier
-- (planning_application_columns reads them from the warehouse). Summing is only right for
-- counts, so this fails on any column outside the explicit list of count columns below, on any
-- column that is not a whole number, and on any name that reads like a percentage, a share, an
-- average or a time taken. A new column must be checked and added here by hand.
{%- set identifiers = ['period_start', 'period_type', 'period_label', 'financial_year_label', 'area_code', 'area_name', 'area_level', 'region_name'] -%}
{%- set counts = [
    'applications_at_beginning_of_the_quarter',
    'applications_received',
    'applications_decided',
    'applications_withdrawn',
    'applications_at_end_of_the_quarter',
    'application_decisions_delegated',
    'applications_accompanied_by_an_environmental_statement',
    'applications_accompanied_by_a_planning_performance_agreement_ppa',
    'applications_given_an_extension_of_time',
    'regulation_3',
    'regulation_4',
    'determination_applications_received_applications_received',
    'decisions_to_intervene',
    'pdr_large_householder_extension_prior_approval_not_required',
    'pdr_large_householder_extension_granted',
    'pdr_large_householder_extension_refused',
    'pdr_offices_to_residential_prior_approval_not_required',
    'pdr_offices_to_residential_granted',
    'pdr_offices_to_residential_refused',
    'pdr_retail_to_residential_prior_approval_not_required',
    'pdr_retail_to_residential_granted',
    'pdr_retail_to_residential_refused',
    'pdr_retail_and_sui_generis_uses_to_residential_prior_approval_not_required',
    'pdr_retail_and_sui_generis_uses_to_residential_granted',
    'pdr_retail_and_sui_generis_uses_to_residential_refused',
    'pdr_agricultural_to_residential_prior_approval_not_required',
    'pdr_agricultural_to_residential_granted',
    'pdr_agricultural_to_residential_refused',
    'pdr_school_and_nursery_from_various_uses_prior_approval_not_required',
    'pdr_school_and_nursery_from_various_uses_granted',
    'pdr_school_and_nursery_from_various_uses_refused',
    'pdr_school_or_nursery_from_various_and_temporary_school_buildings_on_vacant_commercial_land_prior_approval_not_required',
    'pdr_school_or_nursery_from_various_and_temporary_school_buildings_on_vacant_commercial_land_granted',
    'pdr_school_or_nursery_from_various_and_temporary_school_buildings_on_vacant_commercial_land_refused',
    'pdr_agricultural_buildings_to_flexible_uses_prior_approval_not_required',
    'pdr_agricultural_buildings_to_flexible_uses_granted',
    'pdr_agricultural_buildings_to_flexible_uses_refused',
    'pdr_storage_or_distribution_centres_to_residential_prior_approval_not_required',
    'pdr_storage_or_distribution_centres_to_residential_granted',
    'pdr_storage_or_distribution_centres_to_residential_refused',
    'pdr_storage_or_distribution_centres_and_light_industrial_to_residential_prior_approval_not_required',
    'pdr_storage_or_distribution_centres_and_light_industrial_to_residential_granted',
    'pdr_storage_or_distribution_centres_and_light_industrial_to_residential_refused',
    'pdr_light_industrial_to_residential_prior_approval_not_required',
    'pdr_light_industrial_to_residential_granted',
    'pdr_light_industrial_to_residential_refused',
    'pdr_shops_and_some_other_specified_high_street_uses_to_office_prior_approval_not_required',
    'pdr_shops_and_some_other_specified_high_street_uses_to_office_granted',
    'pdr_shops_and_some_other_specified_high_street_uses_to_office_refused',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_commercial_or_mixed_use_building_prior_approval_not_required',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_commercial_or_mixed_use_building_granted',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_commercial_or_mixed_use_building_refused',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_blocks_of_flats_prior_approval_not_required',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_blocks_of_flats_granted',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_blocks_of_flats_refused',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_dwellinghouses_prior_approval_not_required',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_dwellinghouses_granted',
    'pdr_building_upwards_to_create_dwellinghouses_on_detached_dwellinghouses_refused',
    'pdr_building_upwards_householder_extensions_prior_approval_not_required',
    'pdr_building_upwards_householder_extensions_granted',
    'pdr_building_upwards_householder_extensions_refused',
    'pdr_building_upwards_to_create_dwellinghouses_on_commercial_or_mixed_use_buildings_in_a_terrace_prior_approval_not_required',
    'pdr_building_upwards_to_create_dwellinghouses_on_commercial_or_mixed_use_buildings_in_a_terrace_granted',
    'pdr_building_upwards_to_create_dwellinghouses_on_commercial_or_mixed_use_buildings_in_a_terrace_refused',
    'pdr_building_upwards_to_create_dwellinghouses_on_dwellinghouses_in_a_terrace_prior_approval_not_required',
    'pdr_building_upwards_to_create_dwellinghouses_on_dwellinghouses_in_a_terrace_granted',
    'pdr_building_upwards_to_create_dwellinghouses_on_dwellinghouses_in_a_terrace_refused',
    'pdr_demolition_of_buildings_and_construction_of_dwellinghouses_prior_approval_not_required',
    'pdr_demolition_of_buildings_and_construction_of_dwellinghouses_granted',
    'pdr_demolition_of_buildings_and_construction_of_dwellinghouses_refused',
    'pdr_commercial_business_and_service_to_residential_prior_approval_not_required',
    'pdr_commercial_business_and_service_to_residential_granted',
    'pdr_commercial_business_and_service_to_residential_refused',
    'pdr_all_others_prior_approval_not_required',
    'pdr_all_others_granted',
    'pdr_all_others_refused',
    'notifications',
    'certificates_of_lawful_development',
    'certificates_of_appropriate_alternative_development',
    'certificates_of_lawfulness_of_proposed_works_to_listed_buildings',
    'enforcement_notices_issued',
    'stop_notices_served',
    'temporary_stop_notices_served',
    'planning_contravention_notices_served',
    'breach_of_condition_notices_served',
    'enforcement_injunctions_granted',
    'enforcement_injunctions_rejected',
    'enforcement_warning_notices_issued'
] %}
with columns_ as (
    select column_name, data_type
    from `{{ ref('stg_planning_decisions').database }}`.`{{ ref('stg_planning_decisions').schema }}`.INFORMATION_SCHEMA.COLUMNS
    where table_name = '{{ ref('stg_planning_decisions').identifier }}'
      and column_name not in ({% for c in identifiers %}'{{ c }}'{% if not loop.last %}, {% endif %}{% endfor %})
)

select column_name, data_type, 'not in the list of count columns' as problem
from columns_
where column_name not in ({% for c in counts %}'{{ c }}'{% if not loop.last %}, {% endif %}{% endfor %})

union all

select column_name, data_type, 'not a whole number'
from columns_
where data_type != 'INT64'

union all

select column_name, data_type, 'name reads like a rate or a time taken'
from columns_
where regexp_contains(column_name, r'(percent|pct|share|proportion|ratio|rate|average|median|mean|within|weeks|days|time_taken)')
