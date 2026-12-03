-- One row per calendar quarter from 2006 to the current quarter: the hub that joins industries and firms on the quarter.
select
    quarter,
    concat(cast(extract(year from quarter) as string), ' Q', cast(extract(quarter from quarter) as string)) as quarter_label,
    extract(year from quarter) as year
from unnest(generate_date_array('2006-01-01', date_trunc(current_date(), quarter), interval 1 quarter)) as quarter
