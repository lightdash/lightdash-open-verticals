-- Census 2021 topic summaries, one row per neighbourhood, table and category, long as loaded.
-- `measure` is a stable key per table and category: the table id, then the category text after its
-- topic prefix in lower snake case (`ts054_owned_owns_outright`). Parent and child categories sit side
-- by side and each table's total is a category too, so never sum across categories; shares are worked
-- out within one table, because ONS perturbs counts and totals differ slightly between tables.
select
    table_id,
    lsoa_code,
    lsoa_name,
    category,
    concat(
        lower(table_id), '_',
        trim(regexp_replace(lower(regexp_replace(category, r'^[^:]+: ', '')), r'[^a-z0-9]+', '_'), '_')
    ) as measure,
    value
from {{ source('raw', 'census_2021') }}
