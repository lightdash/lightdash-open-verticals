-- To 2009-10 and 2010 Q1 the publisher lists Sedgemoor and South Somerset twice, and gives West
-- Somerset's code to South Shropshire too. The extra rows sit in the sheet's Shropshire block,
-- whose ministry codes are 32xx; Somerset's districts are 33xx. Somerset's figures in the fact
-- must be the Somerset block alone, so the Shropshire rows are not counted in Somerset.
{%- set fact_sql -%}
select period_label, tenure, stage, value
from {{ ref('fct_house_building') }}
where local_authority_code = 'E06000066' and period_start < '2010-04-01'
{%- endset -%}
{%- set block_sql -%}
select period_label, tenure, stage, sum(value) as value
from {{ ref('stg_house_building') }}
where area_level = 'local_authority' and substr(publisher_code, 2, 2) = '33' and period_start < '2010-04-01'
group by 1, 2, 3
{%- endset -%}
{{ rows_that_differ(fact_sql, block_sql, ['period_label', 'tenure', 'stage'], ['value']) }}
