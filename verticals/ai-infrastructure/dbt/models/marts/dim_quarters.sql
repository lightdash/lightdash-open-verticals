-- One row per calendar quarter from the first month loaded to the end of 2030. The hub that joins every source on
-- the quarter in the semantic layer: company figures, construction, imports, AI clusters, AI chips and data centres.
-- Quarters after today are there for data centre plans; every other source stops at the latest quarter it has.
select
    quarter,
    extract(year from quarter) as year,
    format_date('%Y Q%Q', quarter) as quarter_label,
    quarter > current_date() as is_future
from unnest(generate_date_array(date '{{ var("first_month") }}', date '2030-10-01', interval 1 quarter)) as quarter
