-- Unit-style test of the rule the lookup uses to choose links, on made-up links: OLD to MID
-- in 2020 has taken effect; MID to NEW in 2099 has not, so it must be ignored. Fails with a
-- row for each link that is wrongly kept or wrongly dropped.
with made_up as (
    select 'OLD' as old_code, 'MID' as new_code, date '2020-04-01' as effective_date
    union all select 'MID', 'NEW', date '2099-04-01'
    union all select 'SAME', 'SAME', date '2020-04-01'
    union all select 'NONE', cast(null as string), date '2020-04-01'
),

kept as (
    {{ links_in_force('made_up') }}
)

select 'wrongly kept' as problem, old_code, new_code from kept where old_code != 'OLD'
union all
select 'wrongly dropped', 'OLD', 'MID' from (select 1) where not exists (select 1 from kept where old_code = 'OLD' and new_code = 'MID')
