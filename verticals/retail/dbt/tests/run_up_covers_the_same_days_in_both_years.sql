-- The 2010 and 2011 seasons are compared over the same days: 3 September to 9 December, 14 weeks. A row here
-- means one year's run-up starts or ends on a different day, or the run-up reaches a year it should not.
select year, min(invoice_date) as first_day, max(invoice_date) as last_day, min(run_up_week) as first_week, max(run_up_week) as last_week
from {{ ref('fct_daily_sales') }}
where is_run_up
group by year
having year not in (2010, 2011)
    or min(invoice_date) < date(year, 9, 3) or min(invoice_date) > date(year, 9, 5)
    or max(invoice_date) != date(year, 12, 9)
    or min(run_up_week) != 1 or max(run_up_week) != 14
