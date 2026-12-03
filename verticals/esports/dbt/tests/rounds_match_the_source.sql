-- fct_rounds must hold every kept round exactly once: 6,508 rounds in the 1k release.
select 'row count is ' || cast(count(*) as string) as problem
from {{ ref('fct_rounds') }}
having count(*) != 6508
union all
select 'missing round ' || rounds.match_id || '/' || cast(rounds.round_idx as string)
from {{ ref('stg_rounds') }} rounds
left join {{ ref('fct_rounds') }} facts using (match_id, round_idx)
where facts.match_id is null
