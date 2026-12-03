{{ config(tags=['freshness']) }}
-- The sale file normally runs about two months behind. Fails if the newest
-- sale is more than 100 days old, which means the feed has stalled.
select max(sale_date) as newest_sale
from {{ ref('fct_sales') }}
having date_diff(current_date(), max(sale_date), day) > 100
