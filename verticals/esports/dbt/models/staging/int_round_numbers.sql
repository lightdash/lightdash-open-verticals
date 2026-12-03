{{ config(materialized='table') }}
-- The round's real number in the match, from the score when it began. The dataset's own index can skip a round
-- it did not keep, so index plus one is not always the round number.
select
    match_id,
    round_idx,
    max(t_score + ct_score) + 1 as round_number
from {{ ref('int_round_players') }}
group by 1, 2
