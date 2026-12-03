-- inferred_share is the share of a row's value that came from rows placed by inference. It is 0
-- on every row that is not inferred, above 0 and at most 1 on inferred rows with a value, and on
-- Shropshire's rows it equals the share of the Shropshire-block rows in the staged figures.
with block as (
    select period_label, tenure, stage, sum(value) as block_value
    from {{ ref('stg_house_building') }}
    where concat(publisher_code, ' ', area_code) in ('N3210 E07000188', 'X3215 E07000189', 'K3225 E07000191')
    group by 1, 2, 3
)

select fact.period_label, fact.tenure, fact.stage, fact.mapping_status, fact.value, fact.inferred_share, block.block_value
from {{ ref('fct_house_building') }} fact
left join block
    on fact.local_authority_code = 'E06000051'
    and block.period_label = fact.period_label and block.tenure = fact.tenure and block.stage = fact.stage
where fact.inferred_share is null
   or (fact.mapping_status != 'inferred' or fact.mapping_status is null) and fact.inferred_share != 0
   or fact.mapping_status = 'inferred' and fact.value != 0 and fact.inferred_share > 1
   or block.block_value is not null and fact.value != 0
      and abs(fact.inferred_share - block.block_value / fact.value) > 1e-9
   or (fact.mapping_status = 'inferred') != (block.block_value is not null)
