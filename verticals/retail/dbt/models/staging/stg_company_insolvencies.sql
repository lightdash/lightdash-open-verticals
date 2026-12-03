-- Company insolvencies as the Insolvency Service counts them in its tables: bulk liquidations, administrations
-- that turned into liquidations (already counted as administrations) and moratoriums are left out.
select
    month,
    register_location,
    case_type,
    sic_section,
    sic_division,
    sic_class,
    sic_subclass,
    insolvencies
from {{ source('raw', 'company_insolvencies') }}
where not is_bulk
    and case_type not in ('Administration to CVL', 'Moratorium')
