-- For all retailing, December's average week should be the highest of every complete year from 2000.
-- A year returned here is either a broken load or a real finding (a year when November overtook December), so it
-- warns and does not stop the refresh.
{{ config(severity='warn') }}
with ranked as (
    select
        year,
        month_name,
        row_number() over (partition by year order by weekly_sales_gbp desc) as position
    from {{ ref('fct_retail_sales') }}
    where sector = 'All retailing' and is_complete_year and year >= 2000
)

select year, month_name
from ranked
where position = 1 and month_name != 'December'
