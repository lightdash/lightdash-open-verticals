-- One row per month from 2003, when Ofgem's switching figures start, to the current month. The hub that joins the
-- monthly sources in the semantic layer: tariff prices, wholesale prices, consumer prices, switching and Britain's grid.
select
    month_start,
    extract(year from month_start) as year
from unnest(generate_date_array(date '2003-01-01', date_trunc(current_date(), month), interval 1 month)) as month_start
