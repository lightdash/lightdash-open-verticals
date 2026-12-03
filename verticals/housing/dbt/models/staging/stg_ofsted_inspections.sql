-- Ofsted latest inspection per open state-funded school in England, one row per URN, under the
-- published column names. Dates (published `dd/mm/yyyy`) become dates and counts and ages become whole
-- numbers; every other column stays text as published. Two inspection regimes sit side by side (the
-- report card framework from November 2025 and the previous framework's grades 1 to 4) and are never
-- combined here. In the three category of concern columns `none recorded` means "not in a category of
-- concern" and empty means no such inspection.
select
    * replace (
        safe.parse_date('%d/%m/%Y', school_open_date) as school_open_date,
        safe_cast(the_income_deprivation_affecting_children_index_idaci_quintile as int64) as the_income_deprivation_affecting_children_index_idaci_quintile,
        safe_cast(total_number_of_pupils as int64) as total_number_of_pupils,
        safe_cast(statutory_lowest_age as int64) as statutory_lowest_age,
        safe_cast(statutory_highest_age as int64) as statutory_highest_age,
        safe.parse_date('%d/%m/%Y', inspection_start_date) as inspection_start_date,
        safe.parse_date('%d/%m/%Y', publication_date) as publication_date,
        safe.parse_date('%d/%m/%Y', inspection_start_date_of_latest_oeif_graded_inspection) as inspection_start_date_of_latest_oeif_graded_inspection,
        safe.parse_date('%d/%m/%Y', publication_date_of_latest_oeif_graded_inspection) as publication_date_of_latest_oeif_graded_inspection,
        safe.parse_date('%d/%m/%Y', date_of_latest_ungraded_inspection) as date_of_latest_ungraded_inspection,
        safe.parse_date('%d/%m/%Y', ungraded_inspection_publication_date) as ungraded_inspection_publication_date
    )
from {{ source('raw', 'ofsted_inspections') }}
