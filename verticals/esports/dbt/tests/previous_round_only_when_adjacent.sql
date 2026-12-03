-- The round before is only known when the dataset kept it.
select facts.match_id, facts.round_idx
from {{ ref('fct_rounds') }} facts
left join {{ ref('fct_rounds') }} previous
    on previous.match_id = facts.match_id and previous.round_number = facts.round_number - 1
where previous.match_id is null and facts.previous_round_winner_team is not null
