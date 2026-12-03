-- The extra Sedgemoor, South Somerset and West Somerset-coded rows to 2009-10 and 2010 Q1 are
-- placed in Shropshire (mapping_status inferred) only because of this reconciliation against the
-- publisher's own totals: Shropshire's all-tenure completions in the fact must equal the
-- published Shropshire county row (plus, from April 2009, the new Shropshire unitary row
-- published beside it).
-- * Financial years 1980-81 to 2009-10, within 10. Every published figure is rounded to 10 and
--   the county row is rounded on its own rather than summed from its rounded districts; the
--   measured largest difference is 10, and without the inferred rows the fact is 220 to 750
--   short every year.
-- * Calendar quarters 2005 Q1 to 2010 Q1, within 20: the measured largest difference is 20
--   (2008 Q1), every other quarter 0 or 10; without the inferred rows the fact is 40 to 210
--   short every quarter.
-- If the data stops supporting the placement, this fails.
with fact as (
    select period_type, period_label, value
    from {{ ref('fct_house_building') }}
    where local_authority_code = 'E06000051' and tenure = 'all' and stage = 'completions'
),

published as (
    select period_type, period_label, sum(value) as value
    from {{ ref('stg_house_building') }}
    where area_code in ('E10000026', 'E06000051')
      and tenure = 'all' and stage = 'completions'
      and (
        (period_type = 'financial_year' and period_start between '1980-04-01' and '2009-04-01')
        or (period_type = 'quarter' and period_start between '2005-01-01' and '2010-01-01')
      )
    group by 1, 2
)

select published.period_type, published.period_label, fact.value as fact_value, published.value as county_value
from published
left join fact using (period_type, period_label)
where fact.value is null
   or abs(fact.value - published.value) > if(published.period_type = 'quarter', 20, 10)

union all

select period_type, concat('expected ', if(period_type = 'quarter', '21', '30'), ' periods'), count(*), null
from published
group by 1
having count(*) != if(period_type = 'quarter', 21, 30)
