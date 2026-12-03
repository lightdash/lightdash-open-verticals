-- Citizens Advice supplier ratings, one row per measure, supplier and quarter, with the supplier named as it is for
-- market share. The sheets spell some suppliers differently (ScottishPower, Co-Operative Energy), so the seed maps
-- the published name first and supplier_name() tidies the rest the same way as Ofgem's names.
select
    ratings.measure,
    ratings.supplier_published,
    coalesce(names.supplier, {{ supplier_name('ratings.supplier_published') }}) as supplier,
    ratings.quarter_start,
    ratings.value
from {{ source('raw', 'citizens_advice_ratings') }} ratings
left join {{ ref('citizens_advice_supplier_names') }} names using (supplier_published)
