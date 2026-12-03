select fct.n as fct_rows, stg.n as staged_rows
from (select count(*) n from {{ ref('fct_sales') }}) fct
cross join (select count(*) n from {{ ref('stg_price_paid') }}) stg
where fct.n != stg.n
