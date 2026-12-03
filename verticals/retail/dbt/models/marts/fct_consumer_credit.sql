-- Consumer credit to UK households from the Bank of England, one row per product (credit cards, and other consumer
-- credit, which leaves out student loans) and month since 1993. Amounts are millions of pounds. Seasonally adjusted
-- figures take the season out; not seasonally adjusted ones keep November's and December's borrowing and January's
-- repayments.
-- growth_on_the_year follows the Bank's method: it compounds each month's seasonally adjusted net lending over the
-- amount owed the month before, so it is not distorted by write-offs and reclassifications that move the amount owed.
with published as (
    select
        product,
        month_start,
        max(if(measure = 'Amount owed' and adjustment = 'Seasonally adjusted', value_millions, null)) as owed_sa_millions,
        max(if(measure = 'Amount owed' and adjustment = 'Not seasonally adjusted', value_millions, null)) as owed_nsa_millions,
        max(if(measure = 'Net lending' and adjustment = 'Seasonally adjusted', value_millions, null)) as net_lending_sa_millions,
        max(if(measure = 'Net lending' and adjustment = 'Not seasonally adjusted', value_millions, null)) as net_lending_nsa_millions,
        max(if(measure = 'Gross lending' and adjustment = 'Seasonally adjusted', value_millions, null)) as gross_lending_sa_millions,
        max(if(measure = 'Gross lending' and adjustment = 'Not seasonally adjusted', value_millions, null)) as gross_lending_nsa_millions
    from {{ ref('stg_boe_consumer_credit') }}
    group by 1, 2
),

-- The Bank publishes credit cards and all consumer credit (excluding student loans); the rest is the difference.
wide as (
    select * from published where product = 'Credit cards'
    union all
    select
        'Other consumer credit' as product,
        total.month_start,
        total.owed_sa_millions - cards.owed_sa_millions,
        total.owed_nsa_millions - cards.owed_nsa_millions,
        total.net_lending_sa_millions - cards.net_lending_sa_millions,
        total.net_lending_nsa_millions - cards.net_lending_nsa_millions,
        total.gross_lending_sa_millions - cards.gross_lending_sa_millions,
        total.gross_lending_nsa_millions - cards.gross_lending_nsa_millions
    from published total
    inner join published cards on cards.month_start = total.month_start and cards.product = 'Credit cards'
    where total.product = 'All consumer credit'
),

monthly_growth as (
    select
        *,
        safe_divide(net_lending_sa_millions, lag(owed_sa_millions) over (partition by product order by month_start)) as month_growth
    from wide
),

growth as (
    select
        *,
        exp(sum(ln(1 + month_growth)) over twelve) - 1 as compounded_growth,
        count(month_growth) over twelve as growth_months
    from monthly_growth
    window twelve as (partition by product order by month_start rows between 11 preceding and current row)
),

newest as (
    select max(month_start) as newest_month from wide
)

select
    product,
    if(product = 'Credit cards', 1, 2) as product_order,
    month_start,
    extract(year from month_start) as year,
    extract(month from month_start) as month_of_year,
    format_date('%B', month_start) as month_name,
    month_start = newest.newest_month as is_latest_month,
    extract(year from month_start) < extract(year from newest.newest_month)
        or extract(month from newest.newest_month) = 12 as is_complete_year,
    owed_sa_millions,
    owed_nsa_millions,
    net_lending_sa_millions,
    net_lending_nsa_millions,
    gross_lending_sa_millions,
    gross_lending_nsa_millions,
    if(growth_months = 12, compounded_growth, null) as growth_on_the_year
from growth
cross join newest
