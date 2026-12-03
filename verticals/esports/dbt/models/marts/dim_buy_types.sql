-- The four buy types, the hub that lets both games' round sides be compared by what a side bought.
select 'Pistol round' as buy_type, 1 as buy_type_order
union all select 'Saving (pistols only)', 2
union all select 'Partial buy', 3
union all select 'Full buy', 4
