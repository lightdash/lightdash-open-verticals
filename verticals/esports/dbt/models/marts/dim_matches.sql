-- One row per match. Matches have no names or dates, so each gets a label such as "Mirage match 3".
with wins as (
    select
        match_id,
        count(*) as rounds_kept,
        countif(winner_side = 'T') as t_rounds_won,
        countif(winner_side = 'CT') as ct_rounds_won
    from {{ ref('int_round_ticks') }}
    group by 1
)

select
    matches.match_id,
    matches.map,
    matches.map_name,
    concat(matches.map_name, ' match ', cast(row_number() over (partition by matches.map order by matches.match_id) as string)) as match_label,
    wins.rounds_kept,
    wins.t_rounds_won,
    wins.ct_rounds_won,
    matches.split,
    coalesce(poses.pose_detail, 'No body poses') as pose_detail
from {{ ref('stg_matches') }} matches
join wins using (match_id)
left join (select distinct match_id, 'Thinned as loaded: 2 a second' as pose_detail from {{ ref('stg_poses_thin') }}) poses using (match_id)
